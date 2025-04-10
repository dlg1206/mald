import logging
import os
import subprocess

import pandas as pd

COMMANDS_OF_INTEREST = ['execve', 'connect', 'socket', 'chmod']     # TODO - more dynamic way to define this?


def _run_strace2csv(strace_dump_path: str, strace_output_csv_path: str) -> None:
    """
    Run the strace2csv command

    :param strace_dump_path: Path to the strace dump
    :param strace_output_csv_path: Path to file to write the csv to
    """

    result = subprocess.run(['strace2csv', strace_dump_path, '--out', strace_output_csv_path], stderr=subprocess.PIPE)
    # if result.returncode != 0:
    #     raise Exception(f"Failed to run strace for {strace_dump_path}: {result.stderr.decode('utf-8')}")


def parse_for_unsafe_commands(strace_dump_path: str, strace_output_csv_path: str) -> pd.DataFrame:
    """
    Parse the strace dump and search for unsafe commands

    :param strace_dump_path: Path to the strace dump
    :param strace_output_csv_path: Path to file to write the strace2csv csv to
    :return: Dataframe with unsafe commands
    """
    # ensure ends with '.csv'
    strace_output_csv_path = strace_output_csv_path \
        if strace_output_csv_path.endswith('.csv') else strace_output_csv_path + '.csv'
    # run strace2csv
    _run_strace2csv(strace_dump_path, strace_output_csv_path)
    # todo - check if success before continuing
    df = pd.read_csv(strace_output_csv_path)
    """
    there will always be one execve call in the very first line. this is definitely benign, so we 
    can ignore it. We want to get the rows in the df that have a suspicious syscall, namely the ones
    in the COMMANDS_OF_INTEREST list. if the df is not empty, eg contains calls to these suspicious calls,
    we write the df to a csv. Otherwise, we add the model to a list of clean repos.
    """
    first_execve_index = df[df['syscall'] == 'execve'].index[0]
    df = df.drop(first_execve_index)
    return df[df['syscall'].isin(COMMANDS_OF_INTEREST)]


# Unused method?
# TODO - determine usage of this method
def parse_strace_text():
    malicious_commands = []
    searching = ['exec(', 'eval(', 'connect(', 'socket(']
    all_files = os.listdir('./results')
    # we first want to go thru the strace csvs to find any sockets or any unexpected execv's
    strace_files_anlayse = [os.path.join('./results', *filename.split("/")) for filename in all_files if
                            'strace_output.txt' in filename]
    for file in strace_files_anlayse:
        with open(file, 'r') as f:
            for line in f:
                if any(s in line for s in searching):
                    malicious_commands.append(line)
        # for each command for each file, if there is something malicious we will write it to a file
        malicious_dir = './results' / 'malicious_dynamic/'
        idx = file.find('strace_output.txt')
        last_slash = file.rfind('/')
        model_name = file[last_slash + 1:idx] + 'malicious_strace.txt'
        malicious_filepath = os.path.join(malicious_dir, *model_name.split('/'))
        with open(malicious_filepath, 'w') as f:
            for line in malicious_commands:
                f.write(f"{line}\n")
                f.write('\n')


if __name__ == '__main__':

    logging.basicConfig(level=logging.DEBUG,  # Set the logging level to DEBUG
                        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',  # Define the log message format
                        datefmt='%Y-%m-%d %H:%M:%S',  # Define the date format
                        filename=f'app_parse_tracer.log',  # Log messages to a file named 'app.log'
                        filemode='w')  # Open the log file in write mode
    logger = logging.getLogger(os.path.basename(__file__))

    clean_repos = parse_for_unsafe_commands()
    filepath = os.path.join('./results', 'safe_dynamic_model_files.txt')
    with open(filepath, 'w') as f:
        for line in clean_repos:
            f.write(f"{line}\n")

    # parse_strace_text()
