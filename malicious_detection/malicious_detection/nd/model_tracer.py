import csv
import inspect
import logging
import opcode
import os
import pickle
import subprocess
import sys
from types import FrameType
from typing import Any, Callable

import dill
import joblib
import numpy as np
import onnx
import tensorflow as tf
import torch

from util.model import SerializationMethod

DEBUG = False


class TraceContext:
    """
    A context manager for recording the stack trace to a csv
    """

    def __init__(self, trace_output_csv_file: str):
        """
        Create new TraceContext instance

        :param trace_output_csv_file: Path to csv file to write to
        """
        # ensure file ends with '.csv'
        self._trace_output_csv_file = trace_output_csv_file \
            if trace_output_csv_file.endswith('.csv') else trace_output_csv_file + '.csv'
        self._writer = None

    def _trace_with_csv(self) -> Callable[[FrameType, str, Any], Callable]:
        """
        Returns a trace function that logs specific Python runtime events to a CSV writer.

        :return: Callable: A trace function that takes (frame, event, arg) and returns itself to continue tracing
        """

        def analyze(frame: FrameType, event: str, arg: Any) -> Callable:
            """
            Actual trace function that inspects and logs runtime events during Python execution.

            :param frame: The current stack frame
            :param event: The type of trace event
            :param arg: Event-specific data
            """
            frame.f_trace_opcodes = True
            # get function code
            function_code = frame.f_code
            offset = frame.f_lasti
            # get function name
            function_name = function_code.co_name
            # if "load_reduce" not in function_name:
            #     return analyze
            # check if the current opcode is a callback invocation
            if not is_callback_invocation(function_code, offset):
                return analyze
            # get line number
            lineno = frame.f_lineno
            source_lines, start = inspect.getsourcelines(function_code)
            actual_line = source_lines[lineno - start]
            variable_values = []
            for name in frame.f_locals:
                variable_values.append(f"{name}={frame.f_locals[name]}")

            # save output
            self._writer.writerow([event, function_name, lineno, actual_line.strip(), variable_values])
            # prints them f"{event} --> {function_name}:{lineno}"
            # print(f"{event} --> {function_name}:{lineno} {actual_line.strip()}")
            # print(f"\tVariables:")
            # for v in variable_values:
            #    print(f"\t\t{v}")
            # returns the function itself to track the new scope
            return analyze

        return analyze

    def __enter__(self):
        """
        Start tracing to CSV
        """
        # init csv
        output_csv = open(self._trace_output_csv_file, 'w')
        self._writer = csv.writer(output_csv)
        self._writer.writerow(['event', 'function_name', 'line_number', 'line', 'variables'])
        # start trace
        sys.settrace(self._trace_with_csv())
        # yield self
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        """
        Stop tracing to CSV
        """
        # stop trace
        sys.settrace(None)
        # close writer
        if self._writer:
            self._writer = None


def _load_and_trace_model(trace_output_csv_file: str, load_function: Callable) -> None:
    """
    Util wrapper that saves a csv trace of loading a model

    :param trace_output_csv_file: Path to csv file to write to
    :param load_function: Model loading function to trace
    """
    try:
        with TraceContext(trace_output_csv_file):
            load_function()
    except:
        pass


def is_callback_invocation(function_code, offset):
    opcode_name = opcode.opname[function_code.co_code[offset]]
    # print(opcode_name)
    # returns true if it is a call (ignore PRECALL to avoid duplicates)
    return "CALL" in opcode_name and "PRECALL" not in opcode_name


def run_strace(full_file_path, straceCommand, outFile):
    '''running strace on loading the model file.
    the flags allow us to capture the following:
    -f: follow any forks in the program
    -tt: absolute timestamps (with microseconds)
    -T: time spent for system calls
    -y: print paths associated with file descriptor arguments
    -yy:  Print all available information associated with file descriptors
    -s: max string size (ours is set to 2048)
    -o: write data to outfile
    '''

    result = subprocess.run(straceCommand, stderr=subprocess.PIPE)

    # Check if the command was successful
    # if result.returncode != 0:
    #     logger.debug(f"Failed to run strace for {full_file_path}: {result.stderr.decode('utf-8')}")


def analyze_files(file_path: str, method: SerializationMethod):
    """
    Analyze the model

    :param file_path: Path to model to analyze
    :param method: Serialization method to use for analysis
    """
    # get the repo and filename from the file path
    # todo tmp wip
    # repo, file = file_path.rsplit('/', 1)
    repo, file = "tmp", "out"
    # var to track success of analysis
    succeeded = []
    # save the results to a csv file
    filename = file.replace('/', '_') + '_tracer.csv'
    results_file = os.path.join('./results', filename)  # todo - use arg to change where to save

    try:
        # prepare outfile path and strace command
        outFileName = repo.replace('/', '_') + '_' + file + '_strace_output.txt'
        outFilePath = os.path.join("./results", outFileName)
        straceCommand = ['strace', '-f', '-tt', '-T', '-y', '-yy', '-s', '2048', '-o', outFilePath]

        # we check the method of serialization and load accordingly.
        # we set the tracer around the load so that we only trace the load and nothing else
        # we are wrapping the sys tracer in a try/except block bc it may fail if the backend is in C/C++
        # we do the wrapping so that the strace can still run
        match method:
            case SerializationMethod.TENSORFLOW:
                try:
                    with TraceContext(results_file):
                        tf.keras.models.load_model(file_path)
                except:
                    pass

                # run strace
                stringLoader = f'import tensorflow; tensorflow.keras.models.load_model("{file_path}")'
                straceCommand.append('python')
                straceCommand.append('-c')
                straceCommand.append(stringLoader)
                run_strace(file_path, straceCommand, outFilePath)

            case SerializationMethod.NUMPY:
                # load the model and save the trace
                _load_and_trace_model(results_file, lambda: np.load(file_path))

                # run strace
                print("running strace")
                stringLoader = f'import numpy; numpy.load("{file_path}")'
                straceCommand.append('python')
                straceCommand.append('-c')
                straceCommand.append(stringLoader)
                run_strace(file_path, straceCommand, outFilePath)

            case SerializationMethod.ONNX:
                # load the model and save the trace
                _load_and_trace_model(results_file, lambda: onnx.load(file_path))

                # run strace
                stringLoader = f'import onnx; onnx.load("{file_path}")'
                straceCommand.append('python')
                straceCommand.append('-c')
                straceCommand.append(stringLoader)
                run_strace(file_path, straceCommand, outFilePath)

            case SerializationMethod.TORCHSCRIPT:
                # load the model and save the trace
                _load_and_trace_model(results_file, lambda: torch.jit.load(file_path))

                # run strace
                stringLoader = f'import torch; torch.jit.load("{file_path}")'
                straceCommand.append('python')
                straceCommand.append('-c')
                straceCommand.append(stringLoader)
                run_strace(file_path, straceCommand, outFilePath)

            case SerializationMethod.JOBLIB:
                # load the model and save the trace
                _load_and_trace_model(results_file, lambda: joblib.load(file_path))

                # run strace
                stringLoader = f'import joblib; joblib.load("{file_path}")'
                straceCommand.append('python')
                straceCommand.append('-c')
                straceCommand.append(stringLoader)
                run_strace(file_path, straceCommand, outFilePath)

            case SerializationMethod.DILL:
                # load the model and save the trace
                _load_and_trace_model(results_file, lambda: dill.load(file_path))

                # run strace
                stringLoader = f'import dill; dill.load("{file_path}")'
                straceCommand.append('python')
                straceCommand.append('-c')
                straceCommand.append(stringLoader)
                run_strace(file_path, straceCommand, outFilePath)

            case SerializationMethod.PICKLE:
                try:
                    with open(file_path, 'wb') as f:
                        # load the model and save the trace
                        _load_and_trace_model(results_file, lambda: pickle.load(f))  # todo - this has not been tested
                except:
                    pass

                # run strace
                stringLoader = f'import pickle; pickle.load("{file_path}")'
                straceCommand.append('python')
                straceCommand.append('-c')
                straceCommand.append(stringLoader)
                run_strace(file_path, straceCommand, outFilePath)

            case SerializationMethod.TORCH:
                # load the model and save the trace
                _load_and_trace_model(results_file, lambda: torch.load(file_path, map_location=torch.device('cpu')))

                # run strace
                stringLoader = f'import torch; torch.load("{file_path}", map_location=torch.device("cpu"))'
                straceCommand.append('python')
                straceCommand.append('-c')
                straceCommand.append(stringLoader)
                run_strace(file_path, straceCommand, outFilePath)

        succeeded.append(repo)
    except Exception as e:
        print(e)

    print("done")
    # error = e
    # logger.debug(f"Failed to process {file}: {e}")
    # check if our trace actually succeeded. If success, return status, otherwise return status and error message.
    # if succeeded:
    #     return 'success', ''
    # else:
    #     return 'failed', error


if __name__ == '__main__':
    if len(sys.argv) != 3:
        print("Please provide the file and serialization method.")
        sys.exit(1)
    # get file and method from the command line
    file = sys.argv[1]
    method = sys.argv[2]
    log_name = file.replace('/', '_').replace('.', '')

    # check if the entered method is one of the allowed methods
    methods = ['tensorflow', 'numpy', 'onnx', 'TorchScript', 'joblib', 'dill', 'pickle', 'torch']

    if method not in methods:
        print(
            "Please enter one of the following methods: tensorflow, numpy, onnx, TorchScript, joblib, dill, pickle, or torch")
        sys.exit(1)

    logging.basicConfig(level=logging.DEBUG,  # Set the logging level to DEBUG
                        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',  # Define the log message format
                        datefmt='%Y-%m-%d %H:%M:%S',  # Define the date format
                        filename=f'app_dynamic_tracer_{log_name}_{method}.log',
                        # Log messages to a file named 'app.log'
                        filemode='w')  # Open the log file in write mode
    logger = logging.getLogger(os.path.basename(__file__))

    # if the analysis failed print the error
    status, error = analyze_files(file, method)
    if status == 'failed':
        print(f"Analysis failed for {file}: {error}")
