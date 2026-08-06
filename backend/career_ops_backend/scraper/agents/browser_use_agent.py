from browser_use_sdk.v3 import AsyncBrowserUse
from dotenv import load_dotenv
from pathlib import Path
from ast import literal_eval
import traceback
import httpx
from career_ops_backend.config import settings

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
PROMPT_FILE = BASE_DIR.parent / "prompts" / "extract_jobs.txt"


async def extract_jobs(company_url: str):

    print("\n" + "=" * 80)
    print(f"[AGENT] Processing company: {company_url}")
    print("=" * 80)

    # Load prompt
    prompt = PROMPT_FILE.read_text(encoding="utf-8")

    prompt = prompt.replace(
        "{company_url}",
        company_url
    )

    try:

        print("[AGENT] Creating Browser Use client...")
        client = AsyncBrowserUse()

        print("[AGENT] Running Browser Use...")
        result = await client.run(
            prompt,
            model=settings.browser_use_model,
        )

        print("\n" + "=" * 80)
        print("[AGENT] Browser Use Finished")
        print("=" * 80)

        print(f"Session ID : {result.session.id}")
        print(f"Status     : {result.session.status}")

        # ----------------------------------------------------------
        # NEW LOGIC
        # Try downloading jobs.json from Browser Use session
        # ----------------------------------------------------------

        try:

            print("\n[AGENT] Looking for jobs.json...")

            files = await client._http.request(
                "GET",
                f"/sessions/{result.session.id}/files",
                params={
                    "prefix": "jobs.json",
                    "includeUrls": True,
                    "limit": 1
                }
            )

            print("[AGENT] Session Files:")
            print(files)

            if files.get("files"):

                download_url = files["files"][0]["url"]

                print("\n[AGENT] jobs.json found!")
                print(download_url)

                print("\n[AGENT] Downloading jobs.json...")

                response = httpx.get(
                    download_url,
                    timeout=60
                )

                response.raise_for_status()

                jobs_data = response.json()

                print("[AGENT] Download Successful!")

                print("Returned Type:", type(jobs_data))

                if isinstance(jobs_data, dict):

                    print(
                        f"[AGENT] Jobs in downloaded JSON: "
                        f"{len(jobs_data.get('jobs', []))}"
                    )

                return jobs_data

            else:

                print(
                    "\n[AGENT] No jobs.json found."
                )

        except Exception as download_error:

            print("\n[AGENT] Failed to download jobs.json")
            print(download_error)

        # ----------------------------------------------------------
        # FALLBACK
        # ----------------------------------------------------------

        print("\n[AGENT] Falling back to result.output")

        print("\n[AGENT] RAW RESULT TYPE:")
        print(type(result.output))

        print("\n[AGENT] RAW RESULT:")
        print(result.output)

        # CASE 1
        if isinstance(result.output, dict):

            print("\n[AGENT] Output is already a dictionary.")

            print(
                f"[AGENT] Jobs found: "
                f"{len(result.output.get('jobs', []))}"
            )

            return result.output

        # CASE 2
        output = str(result.output)

        print("\n[AGENT] Output converted to string:")
        print(output)

        try:

            parsed = literal_eval(output)

            print("\n[AGENT] Parsed successfully.")

            print(
                f"[AGENT] Jobs found: "
                f"{len(parsed.get('jobs', []))}"
            )

            return parsed

        except Exception as parse_error:

            print("\n[AGENT] Failed to parse output.")
            print(parse_error)

            return {"jobs": []}

    except Exception as e:

        print("\n[AGENT] ERROR")
        print(e)

        traceback.print_exc()

        return {"jobs": []}
