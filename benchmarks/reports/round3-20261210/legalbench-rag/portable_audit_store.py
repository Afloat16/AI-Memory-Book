"""Route the preserved store auditor to a clean replay's paths."""
from pathlib import Path
import argparse
import importlib.util


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--store',type=Path,required=True)
    parser.add_argument('--output-dir',type=Path,required=True)
    args=parser.parse_args()
    args.output_dir.mkdir(parents=True,exist_ok=True)
    source=Path(__file__).with_name('audit_store.py')
    spec=importlib.util.spec_from_file_location('frozen_sections_store_audit',source)
    auditor=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(auditor)
    auditor.STORE=args.store.resolve()
    auditor.ROOT=args.output_dir.resolve()
    auditor.main()


if __name__=='__main__':main()
