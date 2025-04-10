from argparse import Namespace, ArgumentParser

from util.logger import Level, logger

"""
File: __main__.py
Description: Main entrypoint to using malicious detection scripts

@author Derek Garcia
"""


def _execute(args: Namespace) -> None:
    """
    Execute command

    :param args: args to get command details from
    """
    match args.command:
        case "trace":
            # todo
            pass


def _create_parser() -> ArgumentParser:
    """
       Create the Arg parser

       :return: Arg parser
       """
    parser = ArgumentParser(
        description="CLI to for malicious detection scripts",
        prog="mald"
    )
    # logging flags
    parser.add_argument("-l", "--log-level",
                        metavar="<log level>",
                        choices=[Level.INFO.name, Level.DEBUG.name, Level.ERROR.name],
                        help=f"Set log level (Default: INFO) ({[Level.INFO.name, Level.DEBUG.name, Level.ERROR.name]})",
                        default=Level.INFO.name)
    parser.add_argument("-s", "--silent",
                        action="store_true",
                        help="Run in silent mode",
                        default=False)

    # Create subparsers for different commands
    commands = parser.add_subparsers(dest='command', required=True)

    # Create command
    trace = commands.add_parser('trace',
                                help="Parses strace output and sys.settrace command capture "
                                     "to identify potentially malicious files in the specified model file.")
    trace.add_argument('-u', '--url',
                       metavar="<url>",
                       type=str,
                       help="URL of model to temporarily download and scan")

    trace.add_argument('-f', '--file',
                       metavar="<file-path>",
                       type=str,
                       help="Path to model locally to scan")
    # todo - save file output paths?
    return parser


def main() -> None:
    """
    Parse initial arguments and execute commands
    """
    args = _create_parser().parse_args()
    # set logging level
    if args.silent:
        # silent override all
        logger.set_log_level(Level.SILENT)
    elif args.log_level is not None:
        # else update if option
        logger.set_log_level(args.log_level)

    _execute(args)


if __name__ == "__main__":
    main()
