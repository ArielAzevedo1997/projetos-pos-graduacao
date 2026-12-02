import argparse
from datetime import datetime

def data_fim():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data_fim", default=datetime.now().strftime("%Y-%m-%d"))
    args = parser.parse_args()

    return args.data_fim