import argparse
from datetime import datetime

def obter_data_fim():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data_fim", default=datetime.now().strftime("%Y-%m-%d"))
    args = parser.parse_args()

    return datetime.strptime(args.data_fim, "%Y-%m-%d")