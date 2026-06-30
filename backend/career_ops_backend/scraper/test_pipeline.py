import asyncio

from career_ops_backend.scraper.services.sync_service import (
    sync_company
)


async def main():

    result = await sync_company(
        "https://www.goodwinrecruiting.com/"
    )

    print(result)


asyncio.run(main())
