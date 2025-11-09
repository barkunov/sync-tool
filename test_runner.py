import os
from sync_tool import SyncController, parse_rsync_output, print_tree

def run_test():
    """
    A non-interactive test runner for the SyncController.
    """
    print("--- Running Non-Interactive Sync Test ---")

    try:
        # 1. Instantiate the controller in test mode
        controller = SyncController(test_mode=True)
        print("SyncController initialized in test mode.")

        # 2. Set up sophisticated test data
        print("\nSetting up test data...")
        controller.setup_test_data()

        # 3. Define source and destination paths
        source_drive_name = 'source_drive'
        destination_drive_name = 'destination_drive'
        source_dir_name = 'test_dir'

        source_drive_path = controller.get_drive_path(source_drive_name)
        destination_drive_path = controller.get_drive_path(destination_drive_name)

        source_path = os.path.join(source_drive_path, source_dir_name) + '/'
        destination_path = os.path.join(destination_drive_path, source_dir_name)

        print(f"Source: {source_path}")
        print(f"Destination: {destination_path}")

        # 4. Show initial state
        print("\n--- Initial State ---")
        print_tree(source_drive_path)
        print("")
        print_tree(destination_drive_path)

        # 5. Execute the rsync method with dry_run=False
        print("\nExecuting rsync in sync mode (dry_run=False)...")
        stdout, stderr, returncode, command_str = controller.run_rsync(source_path, destination_path, dry_run=False)

        print(f"Executed command: {command_str}")

        # 6. Check the return code and print output
        if returncode != 0:
            print(f"\nRsync failed with error:\n{stderr}")
        else:
            print("\nRsync executed successfully.")
        
        if stdout:
            print("\n--- Rsync Output ---")
            print(stdout)
            changes_by_dir, total_changes = parse_rsync_output(stdout)
            
            # Simplified summary for test runner
            print("\n--- Parsed Summary ---")
            print(f"Total changes: {dict(total_changes)}")

        # 7. Show final state
        print("\n--- Final State ---")
        print_tree(source_drive_path)
        print("")
        print_tree(destination_drive_path)

    except FileNotFoundError as e:
        print(f"Error: {e}")
    except Exception as e:
        print(f"An unexpected error occurred: {e}")
    finally:
        # 8. Clean up test data
        if 'controller' in locals() and controller.test_mode:
            print("\nCleaning up test data...")
            controller.cleanup_test_data()


if __name__ == "__main__":
    run_test()