import subprocess
import os
import questionary
import re
import shutil
from collections import defaultdict
from typing import List, Tuple, Dict, Optional, DefaultDict


class SyncController:
    """
    Handles the core logic for file synchronization operations,
    independent of the user interface.
    """

    def __init__(self, test_mode: bool = False):
        """
        Initializes the SyncController.

        Args:
            test_mode: If True, the controller will use temporary directories
                       for all file operations. Defaults to False.
        """
        self.test_mode = test_mode
        self.tmp_path = os.path.abspath('tmp')
        if self.test_mode and not os.path.exists(self.tmp_path):
            os.makedirs(self.tmp_path)

    def setup_test_data(self) -> None:
        """Creates a sophisticated set of temporary test data for test mode."""
        if not self.test_mode:
            return

        source_drive = os.path.join(self.tmp_path, 'source_drive')
        dest_drive = os.path.join(self.tmp_path, 'destination_drive')

        # Clean up previous test data
        if os.path.exists(source_drive):
            shutil.rmtree(source_drive)
        if os.path.exists(dest_drive):
            shutil.rmtree(dest_drive)

        # Create source structure
        os.makedirs(os.path.join(source_drive, 'test_dir', 'nested_dir_1'))
        with open(os.path.join(source_drive, 'test_dir', 'file_to_add.txt'), 'w') as f:
            f.write('added')
        with open(os.path.join(source_drive, 'test_dir', 'file_to_change.txt'), 'w') as f:
            f.write('source content')
        with open(os.path.join(source_drive, 'test_dir', 'nested_dir_1', 'nested_file.txt'), 'w') as f:
            f.write('nested')

        # Create destination structure
        os.makedirs(os.path.join(dest_drive, 'test_dir', 'dir_to_delete'))
        with open(os.path.join(dest_drive, 'test_dir', 'file_to_delete.txt'), 'w') as f:
            f.write('delete me')
        with open(os.path.join(dest_drive, 'test_dir', 'file_to_change.txt'), 'w') as f:
            f.write('destination content')

    def get_available_drives(self) -> List[str]:
        """
        Lists available drives. In test mode, lists directories in the
        temporary folder. In production, lists volumes in /Volumes.
        """
        if self.test_mode:
            return [d for d in os.listdir(self.tmp_path) if
                    os.path.isdir(os.path.join(self.tmp_path, d)) and not d.startswith('.')]
        try:
            volumes = os.listdir('/Volumes')
            return [v for v in volumes if not v.startswith('.')]
        except FileNotFoundError:
            return []

    def get_drive_path(self, drive_name: str) -> str:
        """Returns the full, absolute path to a drive."""
        if self.test_mode:
            return os.path.abspath(os.path.join(self.tmp_path, drive_name))
        return os.path.join('/Volumes', drive_name)

    def get_directories(self, drive_path: str) -> List[str]:
        """Lists directories at the root of a given path."""
        try:
            return [d for d in os.listdir(drive_path) if
                    os.path.isdir(os.path.join(drive_path, d)) and not d.startswith('.')]
        except FileNotFoundError:
            return []


    def build_rsync_command(source: str, destination: str, dry_run: bool = True) -> List[str]:
        """
        Constructs the rsync command based on the provided parameters.

        Args:
            source: The source path for the sync.
            destination: The destination path for the sync.
            dry_run: If True, includes the --dry-run flag. Defaults to True.

        Returns:
            A list representing the rsync command and its arguments.
        """
        rsync_command = ['rsync', '-a', '-v', '--delete', '--itemize-changes']
        if dry_run:
            rsync_command.append('--dry-run')
        rsync_command.extend([source, destination])
        return rsync_command

    def run_rsync(self, source: str, destination: str, dry_run: bool = True) -> Tuple[
        Optional[str], Optional[str], int, str]:
        """
        Runs the rsync command, returning its output.

        Args:
            source: The source path for the sync.
            destination: The destination path for the sync.
            dry_run: If True, runs rsync with --dry-run. Defaults to True.

        Returns:
            A tuple containing:
            - stdout of the rsync process.
            - stderr of the rsync process.
            - return code of the rsync process.
            - The rsync command string that was executed.
        """
        rsync_command = self.build_rsync_command(source, destination, dry_run=dry_run)
        command_str = ' '.join(rsync_command)

        try:
            process = subprocess.Popen(
                rsync_command,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )
            stdout, stderr = process.communicate()
            return stdout, stderr, process.returncode, command_str
        except FileNotFoundError:
            return None, "Rsync not found. Please make sure it's installed and in your PATH.", 1, command_str

    def cleanup_test_data(self) -> None:
        """Removes the temporary test data directory if it exists."""
        if self.test_mode and os.path.exists(self.tmp_path):
            shutil.rmtree(self.tmp_path)
            print(f"Removed temporary directory: {self.tmp_path}")


def print_tree(startpath: str) -> None:
    """Prints a user-friendly, tree-like representation of a directory."""
    print(f"Directory listing for: {startpath}")
    for root, dirs, files in os.walk(startpath):
        level = root.replace(startpath, '').count(os.sep)
        indent = ' ' * 4 * level
        print(f'{indent}{os.path.basename(root)}/')
        subindent = ' ' * 4 * (level + 1)
        for f in files:
            print(f'{subindent}{f}')


def parse_rsync_output(rsync_output_lines: str) -> Tuple[DefaultDict[str, DefaultDict[str, int]], Dict[str, int]]:
    """
    Parses the complex output of `rsync --itemize-changes`.

    Args:
        rsync_output_lines: The stdout from the rsync command.

    Returns:
        A tuple containing:
        - A dictionary with change counts per directory.
        - A dictionary with the total change counts.
    """
    changes_by_dir = defaultdict(lambda: defaultdict(int))
    total_changes = defaultdict(int)

    lines = rsync_output_lines.splitlines()

    for line in lines:
        if not line:
            continue

        parts = line.split(None, 1)
        if len(parts) < 2:
            continue

        change_code_str = parts[0]
        path = parts[1].strip()

        if path.endswith('/'):
            dir_name = os.path.dirname(path.rstrip('/'))
        else:
            dir_name = os.path.dirname(path)

        if not dir_name:
            dir_name = '.'

        if change_code_str.startswith('*deleting'):
            total_changes['removed'] += 1
            changes_by_dir[dir_name]['removed'] += 1
        elif change_code_str.startswith('>f'):
            if 's' in change_code_str:
                total_changes['files_changed'] += 1
                changes_by_dir[dir_name]['files_changed'] += 1
            else:
                total_changes['files_added'] += 1
                changes_by_dir[dir_name]['files_added'] += 1
        elif change_code_str.startswith('cd'):
            total_changes['dirs_added'] += 1
            changes_by_dir[dir_name]['dirs_added'] += 1

    return changes_by_dir, total_changes


def print_summary(changes_by_dir: DefaultDict[str, DefaultDict[str, int]], total_changes: Dict[str, int],
                  raw_output: str) -> None:
    """Prints a formatted summary of the rsync changes."""
    print("\n--- Summary ---")
    for dir_name, changes in sorted(changes_by_dir.items()):
        print(f"\nDirectory: {dir_name}")
        if changes.get('dirs_added'):
            print(f"  Folders to be created: {changes['dirs_added']}")
        if changes.get('removed'):
            print(f"  Objects to be removed: {changes['removed']}")
        if changes.get('files_added'):
            print(f"  Files to be added: {changes['files_added']}")
        if changes.get('files_changed'):
            print(f"  Files with content changes: {changes['files_changed']}")

    print("\n--- Total ---")
    if total_changes.get('dirs_added'):
        print(f"Total folders to be created: {total_changes['dirs_added']}")
    if total_changes.get('removed'):
        print(f"Total objects to be removed: {total_changes['removed']}")
    if total_changes.get('files_added'):
        print(f"Total files to be added: {total_changes['files_added']}")
    if total_changes.get('files_changed'):
        print(f"Total files with content changes: {total_changes['files_changed']}")

    if not any(total_changes.values()):
        print("No changes detected.")

    if questionary.confirm("Do you want to see the original rsync output?").ask():
        print("\n--- Raw rsync output ---")
        print(raw_output)


def run_test_mode(controller: SyncController) -> None:
    """Handles the logic for running the tool in test mode."""
    if questionary.confirm("Do you want to set up fresh temporary test data?"):
        controller.setup_test_data()

    print("\n--- Initial State ---")
    print_tree(controller.get_drive_path('source_drive'))
    print("")
    print_tree(controller.get_drive_path('destination_drive'))
    print("\n")


def get_user_paths(controller: SyncController) -> Optional[Tuple[str, str]]:
    """Guides the user through selecting source and destination paths."""
    drives = controller.get_available_drives()
    if not drives:
        questionary.print("No drives found.", style="bold red")
        return None

    source_drive_name = questionary.select("Please select the source drive:", choices=drives).ask()
    if not source_drive_name: return None
    source_drive_path = controller.get_drive_path(source_drive_name)

    destination_drive_name = questionary.select("Please select the destination drive:", choices=drives).ask()
    if not destination_drive_name: return None
    destination_drive_path = controller.get_drive_path(destination_drive_name)

    dirs = controller.get_directories(source_drive_path)
    if not dirs:
        questionary.print(f"No directories found in {source_drive_path}", style="bold red")
        return None
    source_dir_name = questionary.select("Please select the source directory:", choices=dirs).ask()
    if not source_dir_name: return None

    source_path = os.path.join(source_drive_path, source_dir_name) + '/'
    destination_path = os.path.join(destination_drive_path, source_dir_name)

    return source_path, destination_path


def main() -> None:
    """Main entry point for the interactive sync tool."""
    questionary.print("Welcome to the Sync Tool!", style="bold")

    mode_choice = questionary.select(
        "Select mode:",
        choices=["Test Mode (uses temporary directories)", "Production Mode (uses actual /Volumes)"]
    ).ask()
    if not mode_choice: return

    test_mode = (mode_choice == "Test Mode (uses temporary directories)")

    try:
        controller = SyncController(test_mode=test_mode)
    except FileNotFoundError as e:
        questionary.print(str(e), style="bold red")
        return

    if test_mode:
        run_test_mode(controller)

    paths = get_user_paths(controller)
    if not paths:
        return
    source_path, destination_path = paths

    action = questionary.select("What do you want to do?", choices=["compare", "sync"]).ask()
    if not action: return
    dry_run = (action == "compare")

    # Confirmation
    questionary.print(f"{controller.build_rsync_command(source_path, destination_path, True)}", style="bold yellow")
    confirm_message = f"This is a {'dry run (compare)' if dry_run else 'SYNC'}. Do you want to execute the proposed command?"
    if not questionary.confirm(confirm_message).ask():
        questionary.print("Rsync operation cancelled.", style="bold red")
        if test_mode:
            if questionary.confirm("Do you want to remove the temporary test data?").ask():
                controller.cleanup_test_data()
        return

    stdout, stderr, returncode, command_str = controller.run_rsync(source_path, destination_path, dry_run=dry_run)

    print(f"\nExecuted rsync command: {command_str}")

    if returncode != 0:
        print(f"Rsync failed with error:\n{stderr}")

    if stdout:
        changes_by_dir, total_changes = parse_rsync_output(stdout)
        print_summary(changes_by_dir, total_changes, stdout)

    if test_mode:
        print("\n--- Final State ---")
        print_tree(controller.get_drive_path('source_drive'))
        print("")
        print_tree(controller.get_drive_path('destination_drive'))
        print("\n")
        if questionary.confirm("Do you want to remove the temporary test data?").ask():
            controller.cleanup_test_data()


if __name__ == "__main__":
    main()
