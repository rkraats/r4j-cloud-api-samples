import sys
from utilities import run_migration

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("{project_key} is required")
    else:
        project_key = sys.argv[1]
        dry_run: bool = sys.argv[2].lower() in ["true", "t", "1"] if len(sys.argv) > 2 and sys.argv[2] is not None else False
        ignore_missing_issues: bool = sys.argv[3].lower() in ["true", "t", "1"] if len(sys.argv) > 3 and sys.argv[3] is not None else False
        print(f"migrate.py - <Project key>: {project_key}, <dry run>: {dry_run}, <ignore missing issues>: {ignore_missing_issues}")
        run_migration(project_key, dry_run, ignore_missing_issues)
        
