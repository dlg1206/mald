import csv
import inspect
import opcode
import subprocess
import sys
from types import FrameType, CodeType
from typing import Any, Callable

from model.serialization import SerializationMethod
from util.logger import logger
from util.timer import Timer

"""
File: model_tracer.py
Description: Trace the stack and save strace output when loading models
"""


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
        self._timer = Timer(False)

    def _trace_with_csv(self) -> Callable[[FrameType, str, Any], Callable]:
        """
        Returns a trace function that logs specific Python runtime events to a CSV writer.
        TODO - this takes a very long time to finish, look into ways to increase performance

        :return: Callable: A trace function that takes (frame, event, arg) and returns itself to continue tracing
        """

        def _is_callback_invocation(function_code: CodeType, offset: int) -> bool:
            """
            Check if the current opcode is a callback invocation.

            :param function_code: The code object of the function being executed.
            :param offset: The offset into the bytecode, which refers to the current execution point.
            :return: True if the current opcode is a call, excluding PRECALL
            """
            opcode_name = opcode.opname[function_code.co_code[offset]]
            # print(opcode_name)
            # returns true if it is a call (ignore PRECALL to avoid duplicates)
            return "CALL" in opcode_name and "PRECALL" not in opcode_name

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
            if not _is_callback_invocation(function_code, offset):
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
        self._timer.start()
        logger.debug_msg(f"Writing stack trace to '{self._trace_output_csv_file}'")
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
        logger.debug_msg(f"Wrote stack trace to '{self._trace_output_csv_file}' in {self._timer.format_time()}")
        # stop trace
        sys.settrace(None)
        self._timer = Timer(False)  # reset timer
        # close writer
        if self._writer:
            self._writer = None


class StraceCommand:
    """
    Wrapper class for the `strace` command
    """

    def __init__(self, strace_dump_path: str):
        """
        Create a new Strace Command template

        :param strace_dump_path: Path to file to save Strace output to
        """
        """
        The flags allow us to capture the following:
            -f:     follow any forks in the program
            -tt:    absolute timestamps (with microseconds)
            -T:     time spent for system calls
            -y:     print paths associated with file descriptor arguments
            -yy:    Print all available information associated with file descriptors
            -s:     max string size (ours is set to 2048)
            -o:     write data to outfile
        The trailing 'python', '-c' prepare to open a python shell to execute input
        """
        self._prefix_args = ['strace', '-f', '-tt', '-T', '-y', '-yy', '-s', '2048', '-o', strace_dump_path,
                             'python', '-c']

    def execute(self, model_file_path: str, string_loader: str) -> None:
        """
        Execute python commands inside a subshell and record with strace

        :param model_file_path: Path to model to analyze
        :param string_loader: String of python code to execute inside subshell
        :raises RuntimeError: If `strace` command fails to run
        """
        args = self._prefix_args + [string_loader]
        timer = Timer()
        logger.debug_msg(f"{model_file_path} | Executing strace")
        logger.debug_msg(f"{model_file_path} | strace command | {' '.join(args)}")
        try:
            subprocess.run(args, stderr=subprocess.PIPE, check=True, text=True)
            logger.debug_msg(f"{model_file_path} | Executed strace in {timer.format_time()}")
        except subprocess.CalledProcessError as e:
            logger.error_msg(f"Failed to run strace for {model_file_path}: {e.stderr}")
            err_msg = e.stderr.lower() if e.stderr else ""
            if "permission denied" in err_msg or "errno 13" in err_msg:
                raise PermissionError() from e
            raise e


def load_and_trace_model(trace_output_csv_path: str, load_function: Callable) -> None:
    """
    Util wrapper that saves a csv trace of loading a model

    :param trace_output_csv_path: Path to csv file to write to
    :param load_function: Model loading function to trace - USE LAMBDA TO DEFER CALL
    """
    # we set the tracer around the load so that we only trace the load and nothing else
    # we are wrapping the sys tracer in a try/except block bc it may fail if the backend is in C/C++
    # we do the wrapping so that the strace can still run
    try:
        with TraceContext(trace_output_csv_path):
            load_function()  # execute the actual load funct. now that the wrapper is recording
    except:
        pass


def analyze_model(model_file_path: str, method: SerializationMethod, trace_output_csv_path: str,
                  strace_dump_path: str) -> None:
    """
    Analyze the model

    :param model_file_path: Path to model to analyze
    :param method: Serialization method to use for analysis
    :param trace_output_csv_path: Path to csv file to write to
    :param strace_dump_path: Path to file to save Strace output to
    """

    # we check the method of serialization and load accordingly.
    logger.info(f"Analyzing '{model_file_path}'")
    strace = StraceCommand(strace_dump_path)  # init strace command
    logger.debug_msg(f"Tracing '{model_file_path}' as '{method.value[0]}'")
    timer = Timer()
    # PURPOSELY DISABLED - takes too long
    # load_and_trace_model(trace_output_csv_path, lambda: method.value[1](model_file_path))
    strace.execute(model_file_path, method.value[1].format(model_file_path=model_file_path))
    logger.debug_msg(f"Traced '{model_file_path}' in {timer.format_time()}")
