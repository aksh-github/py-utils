from fabric import Connection
import sys
import os


# --- LOCAL SSH CONFIGURATION ---
# taken from user at runtime

# REMOTE CONFIG
PROJECT_DIR = "~/py/py-pdf-utils"  # Remote folder containing git repo, Dockerfile, and .env
CONTAINER_NAME = "py-scheduler"
IMAGE_NAME = "py-scheduler"

def ask_to_proceed(step_description):
    """Pauses execution and waits for user approval."""
    while True:
        choice = input(f"\n[PROMPT] {step_description}? (y (default)/n/q to quit): ").strip().lower()
        if choice == 'y' or choice == '':
            print("No response so its YES..")
            return True
        elif choice == 'n':
            print("-> Skipping this step.")
            return False
        elif choice == 'q':
            print("-> Exiting deployment script.")
            sys.exit(0)        

        print("Invalid input. Please enter 'y', 'n', or 'q'.")


def ask_for_connection_settings():
    """Prompt for the SSH connection values before deploying."""
    host = input(f"Enter Host: ").strip()
    user = input(f"Enter User: ").strip()
    key_path = input(f"Enter Key path: ").strip()

    return host, user, os.path.expanduser(key_path)


def main():
    host, user, key_path = ask_for_connection_settings()

    print(f"Connecting to {host}...")
    try:
        with Connection(
            host=host,
            user=user,
            connect_kwargs={"key_filename": key_path}
        ) as conn:
            # Context check 1: Container status
            print(f"\n--- Current Container Status ---")
            conn.run(f"docker ps -a --filter name=^{CONTAINER_NAME}$", warn=True)

            with conn.cd(PROJECT_DIR):
                # Context check 2: Git status before pulling
                print(f"\n--- Current Git Status ---")
                conn.run("git status")

                # Step 1: Pull latest code
                if ask_to_proceed("Pull latest code from Git (git pull)"):
                    conn.run("git pull")

                # Step 2: Build the new image (while old container is still safely running)
                if ask_to_proceed(f"Build Docker image '{IMAGE_NAME}'"):
                    conn.run(f"docker build -t {IMAGE_NAME} .")

                # Step 3: Stop and remove the existing container
                if ask_to_proceed(f"Stop and remove existing container '{CONTAINER_NAME}'"):
                    conn.run(f"docker stop {CONTAINER_NAME}", warn=True)
                    conn.run(f"docker rm {CONTAINER_NAME}", warn=True)

                # Step 4: Start the new container
                if ask_to_proceed(f"Start new container '{CONTAINER_NAME}' on port 5567"):
                    run_cmd = (
                        f"docker run -p 5567:5567 -d "
                        f"--name {CONTAINER_NAME} "
                        f"--restart=unless-stopped "
                        f"--env-file .env {IMAGE_NAME}"
                    )
                    conn.run(run_cmd)

            # Step 5: Verify startup
            if ask_to_proceed("View container status and recent logs"):
                conn.run(f"docker ps --filter name=^{CONTAINER_NAME}$")
                conn.run(f"docker logs --tail 15 {CONTAINER_NAME}")

            # Step 6: Disk cleanup (removes untagged/dangling images left over from previous builds)
            if ask_to_proceed("Clean up unused/dangling Docker images (docker image prune -f)"):
                conn.run("docker image prune -f")
                conn.run("df -h /")  # Shows remaining root disk space

            print("\nDeployment workflow finished!")

    except Exception as e:
        print(f"\n[ERROR] Deployment failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
