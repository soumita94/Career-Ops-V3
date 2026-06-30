import asyncio
from dotenv import load_dotenv

load_dotenv()

from browser_use_sdk.v3 import AsyncBrowserUse

PROMPT = """
Go to https://www.clarkconstruction.com/

Find where this company posts jobs.

Extract ALL active jobs.

Return the first 10 jobs in JSON format.

Also save the COMPLETE dataset into /workspace/jobs.json.
"""


async def main():
    client = AsyncBrowserUse()

    print("=" * 80)
    print("STEP 1 : Creating Workspace")
    print("=" * 80)

    workspace = await client.workspaces.create(
        name="career-ops-test"
    )

    workspace_id = workspace.id

    print("Workspace Created!")
    print("Workspace ID:", workspace_id)

    print("\n" + "=" * 80)
    print("STEP 2 : Starting Browser Use Session")
    print("=" * 80)

    session = await client.sessions.create(
        task=PROMPT,
        workspace_id=workspace_id,
        keep_alive=False
    )

    print("Session Started!")
    print("Session ID:", session.id)

    print("\n" + "=" * 80)
    print("STEP 3 : Waiting for session to finish...")
    print("=" * 80)

    while True:

        session = await client.sessions.get(session.id)

        print(
            f"Status: {session.status} | "
            f"Steps: {session.step_count}"
        )

        if str(session.status).lower().endswith("completed") \
                or str(session.status).lower().endswith("failed") \
                or str(session.status).lower().endswith("cancelled"):
            break

        await asyncio.sleep(5)

    print("\nSESSION FINISHED")
    print("=" * 80)

    print("Final Status :", session.status)
    print("Workspace ID :", session.workspace_id)

    print("\nOUTPUT:")
    print(session.output)

    print("\n" + "=" * 80)
    print("STEP 4 : Listing Workspace Files")
    print("=" * 80)

    files = await client.workspaces.files(
        workspace_id=session.workspace_id,
        include_urls=True
    )

    print(files)

    print("\n")

    if len(files.files) == 0:
        print("❌ No files found in workspace.")
    else:
        print("✅ Files Found:\n")

        for file in files.files:
            print("----------------------------------------")
            print("Path :", file.path)
            print("Size :", file.size)

            if hasattr(file, "url"):
                print("URL  :", file.url)

            print("----------------------------------------")


if __name__ == "__main__":
    asyncio.run(main())