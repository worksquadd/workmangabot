"""Live end-to-end verification for full MangaDex chapter downloads."""

from __future__ import annotations

import os
import random
from dataclasses import dataclass
from pathlib import Path
from zipfile import ZipFile

import pytest

from manga_sdk.core.errors import UnitNotAvailable
from manga_sdk.providers.mangadex import MangaDexSettings
from manga_sdk.sdk import AsyncMangaSDK


@dataclass(frozen=True)
class MangaDexLiveTitleTarget:
    """Represents one stable live MangaDex title target for e2e verification.

    Example:
        target = MangaDexLiveTitleTarget(
            title_id="4141c5dc-c525-4df5-afd7-cc7d192a832f",
            name="Blue Lock",
        )
    """

    title_id: str
    name: str


MANGADEX_LIVE_TITLE_CATALOG: tuple[MangaDexLiveTitleTarget, ...] = (
    MangaDexLiveTitleTarget(
        title_id="77bee52c-d2d6-44ad-a33a-1734c1fe696a",
        name="Kage no Jitsuryokusha ni Naritakute!",
    ),
    MangaDexLiveTitleTarget(
        title_id="e1e38166-20e4-4468-9370-187f985c550e",
        name="Mato Seihei no Slave",
    ),
    MangaDexLiveTitleTarget(
        title_id="801513ba-a712-498c-8f57-cae55b38cc92",
        name="Berserk",
    ),
    MangaDexLiveTitleTarget(
        title_id="b0b721ff-c388-4486-aa0f-c2b0bb321512",
        name="Sousou no Frieren",
    ),
    MangaDexLiveTitleTarget(
        title_id="a77742b1-befd-49a4-bff5-1ad4e6b0ef7b",
        name="Chainsaw Man",
    ),
    MangaDexLiveTitleTarget(
        title_id="d8a959f7-648e-4c8d-8f23-f1f3f8e129f3",
        name="One Punch-Man",
    ),
    MangaDexLiveTitleTarget(
        title_id="1389d660-b9b1-4c6a-81af-eab4dbf3f22b",
        name="Isekai Meikyuu de Harem o",
    ),
    MangaDexLiveTitleTarget(
        title_id="28c77530-dfa1-4b05-8ec3-998960ba24d4",
        name="Otome Game Sekai wa Mob ni Kibishii Sekai desu",
    ),
    MangaDexLiveTitleTarget(
        title_id="58bc83a0-1808-484e-88b9-17e167469e23",
        name="Lv2 kara Cheat datta Moto Yuusha Kouho no Mattari Isekai Life",
    ),
    MangaDexLiveTitleTarget(
        title_id="7643e9f6-8455-4a58-b7e8-bf6cd00f5251",
        name="Tsuki ga Michibiku Isekai Douchuu",
    ),
    MangaDexLiveTitleTarget(
        title_id="bd38c075-8b12-450a-aeee-125e3ac5da4b",
        name="Fukushuu o Koinegau Saikyou Yuusha wa, Yami no Chikara de Senmetsu Musou Suru",
    ),
    MangaDexLiveTitleTarget(
        title_id="6670ee28-f26d-4b61-b49c-d71149cd5a6e",
        name="Mieruko-chan",
    ),
    MangaDexLiveTitleTarget(
        title_id="d7037b2a-874a-4360-8a7b-07f2899152fd",
        name="Mairimashita! Iruma-kun",
    ),
    MangaDexLiveTitleTarget(
        title_id="9d3d3403-1a87-4737-9803-bc3d99db1424",
        name="Ki ni Natteru Hito ga Otoko ja Nakatta",
    ),
    MangaDexLiveTitleTarget(
        title_id="6b958848-c885-4735-9201-12ee77abcb3c",
        name="SPY×FAMILY",
    ),
    MangaDexLiveTitleTarget(
        title_id="55ace2fb-e157-4d76-9e72-67c6bd762a39",
        name="Maou no Ore ga Dorei Elf wo Yome ni Shitanda ga, Dou Medereba Ii?",
    ),
    MangaDexLiveTitleTarget(
        title_id="a25e46ec-30f7-4db6-89df-cacbc1d9a900",
        name="Horimiya",
    ),
    MangaDexLiveTitleTarget(
        title_id="248525ed-ad1c-4ddc-a834-5d6ce66a3ad2",
        name="Arifureta Shokugyou de Sekai Saikyou",
    ),
    MangaDexLiveTitleTarget(
        title_id="37838287-3fe9-443d-9d22-eafc1089140e",
        name="Isekai de Cheat Skill wo Te ni Shita Ore wa, Genjitsu Sekai wo mo Musou Suru: Level Up wa Jinsei wo Kaeta",
    ),
    MangaDexLiveTitleTarget(
        title_id="37f5cce0-8070-4ada-96e5-fa24b1bd4ff9",
        name="Kaguya-sama: Love Is War",
    ),
    MangaDexLiveTitleTarget(
        title_id="b0dc2f88-4e89-4e30-8d68-20116db788ff",
        name="Taida na Akujoku Kizoku ni Tensei shita Ore, Scenario wo Bukkowashitara Kikakugai no Maryoku de Saikyou ni Natta",
    ),
    MangaDexLiveTitleTarget(
        title_id="0b171f64-89a5-4c37-b5f9-75cca57e8787",
        name="Hazure Waku no [Joutai Ijou Skill] de Saikyou ni Natta Ore ga Subete o Juurin Suru made",
    ),
    MangaDexLiveTitleTarget(
        title_id="39b4e02a-f2f2-4ff0-bf2c-f87cf54ab178",
        name="Tensei Kizoku no Isekai Boukenroku ~Jichou wo Shiranai Kamigami no Shito~",
    ),
    MangaDexLiveTitleTarget(
        title_id="5e3a710f-0b0d-482b-9e84-d9c91960c625",
        name="Yancha Gal no Anjou-san",
    ),
    MangaDexLiveTitleTarget(
        title_id="e0589f47-72f9-4e9a-ac31-5b88bcad6220",
        name="Chiyu Mahou no Machigatta Tsukaikata ~Senjou wo Kakeru Kaifuku Youin~",
    ),
    MangaDexLiveTitleTarget(
        title_id="ffe69cc2-3f9e-4eab-a7f7-c963cea9ec25",
        name="Hitoribocchi no Isekai Kouryaku",
    ),
    MangaDexLiveTitleTarget(
        title_id="9d351a80-5037-4334-a020-6985899f5b1f",
        name="Maou ni Natta node, Dungeon Tsukutte Jingai Musume to Honobono Suru",
    ),
    MangaDexLiveTitleTarget(
        title_id="b5b21ca1-bba5-4b9a-8cd1-6248f731650b",
        name="Shuumatsu no Valkyrie",
    ),
    MangaDexLiveTitleTarget(
        title_id="83067b19-bdfb-4ba1-8178-7052e68b41bf",
        name="Goshujinsama to Yuku Isekai Survival!",
    ),
    MangaDexLiveTitleTarget(
        title_id="4141c5dc-c525-4df5-afd7-cc7d192a832f",
        name="Blue Lock",
    ),
)
DEFAULT_LIVE_RANDOM_SEED = 20260330


def _resolve_sample_size(env_name: str, default: int) -> int:
    """Resolve a positive sample size from the environment.

    Args:
        env_name: Environment variable name.
        default: Default value when the variable is unset.

    Returns:
        A positive integer sample size.
    """

    raw_value = os.getenv(env_name)
    if raw_value is None:
        return default
    value = int(raw_value)
    if value < 1:
        raise ValueError(f"{env_name} must be greater than zero.")
    return value


def _resolve_random_seed() -> int:
    """Resolve the live random seed used for title and chapter sampling.

    Args:
        None.

    Returns:
        An integer random seed.
    """

    raw_value = os.getenv("MANGADEX_LIVE_RANDOM_SEED")
    if raw_value is not None:
        return int(raw_value)
    return DEFAULT_LIVE_RANDOM_SEED


def _sample_catalog(
    rng: random.Random,
    *,
    sample_size: int,
) -> list[MangaDexLiveTitleTarget]:
    """Choose a random subset of stable live titles from the fixed catalog.

    Args:
        rng: Random generator used for reproducible sampling.
        sample_size: Number of titles to choose.

    Returns:
        The selected title targets.
    """

    if sample_size > len(MANGADEX_LIVE_TITLE_CATALOG):
        raise ValueError("Requested title sample is larger than the fixed live catalog.")
    return rng.sample(list(MANGADEX_LIVE_TITLE_CATALOG), sample_size)


def _build_output_path(base_dir: Path, *, title_name: str, unit_id: str) -> Path:
    """Build a filesystem-safe export path for one downloaded chapter.

    Args:
        base_dir: Root directory for downloaded artifacts.
        title_name: Human-readable title name.
        unit_id: Provider chapter identifier.

    Returns:
        A path for the chapter CBZ archive.
    """

    safe_title = "".join(character if character.isalnum() else "-" for character in title_name.lower()).strip("-")
    return base_dir / safe_title / f"{unit_id}.cbz"


async def _collect_downloadable_units(
    sdk: AsyncMangaSDK,
    units: list,
    *,
    chapter_sample_size: int,
    seed: int,
    title_id: str,
    title_name: str,
) -> list:
    """Load enough downloadable chapters from a randomized live unit list.

    Args:
        sdk: Active SDK instance.
        units: Candidate chapter list returned by the provider.
        chapter_sample_size: Number of downloadable chapters required.
        seed: Deterministic sampling seed for reproducibility.
        title_id: Provider title identifier.
        title_name: Human-readable title name for diagnostics.

    Returns:
        Loaded downloadable chapters with page data.
    """

    verified_chapters = []
    for unit in units:
        try:
            loaded_unit = await sdk.get_unit_content(unit.id, provider="mangadex")
        except UnitNotAvailable:
            continue
        if not loaded_unit.pages:
            continue
        verified_chapters.append(loaded_unit)
        if len(verified_chapters) == chapter_sample_size:
            return verified_chapters
    assert len(verified_chapters) == chapter_sample_size, (
        f"Live MangaDex catalog target {title_name!r} did not yield enough downloadable chapters. "
        f"seed={seed} title_id={title_id} requested={chapter_sample_size} loaded={len(verified_chapters)}"
    )
    return verified_chapters


@pytest.mark.e2e
async def test_mangadex_live_full_download_random_catalog(tmp_path: Path) -> None:
    """Download random live MangaDex chapters and verify their exported first pages.

    Args:
        tmp_path: Temporary pytest directory for exported archives.

    Returns:
        None.
    """

    title_sample_size = _resolve_sample_size("MANGADEX_LIVE_TITLE_SAMPLE_SIZE", 5)
    chapter_sample_size = _resolve_sample_size("MANGADEX_LIVE_CHAPTER_SAMPLE_SIZE", 5)
    seed = _resolve_random_seed()
    rng = random.Random(seed)
    selected_titles = _sample_catalog(rng, sample_size=title_sample_size)

    async with AsyncMangaSDK(mangadex=MangaDexSettings(), default_provider="mangadex") as sdk:
        for target in selected_titles:
            units = await sdk.list_units(target.title_id, provider="mangadex")
            assert len(units) >= chapter_sample_size, (
                f"Live MangaDex catalog target {target.name!r} no longer has enough chapters for sampling. "
                f"seed={seed} title_id={target.title_id} units={len(units)}"
            )

            randomized_units = units[:]
            rng.shuffle(randomized_units)
            verified_chapters = await _collect_downloadable_units(
                sdk,
                randomized_units,
                chapter_sample_size=chapter_sample_size,
                seed=seed,
                title_id=target.title_id,
                title_name=target.name,
            )

            for chapter in verified_chapters:
                output_path = _build_output_path(
                    tmp_path,
                    title_name=target.name,
                    unit_id=chapter.id,
                )
                archive_path = await sdk.export_cbz(chapter, output_path, provider="mangadex")

                assert archive_path.exists(), (
                    f"Live MangaDex export did not create the archive. "
                    f"seed={seed} title={target.name} chapter={chapter.id}"
                )

                with ZipFile(archive_path) as archive:
                    archive_names = archive.namelist()
                    image_entries = [name for name in archive_names if name != "manifest.json"]
                    assert len(image_entries) == len(chapter.pages), (
                        f"Live MangaDex export missed pages. "
                        f"seed={seed} title={target.name} chapter={chapter.id} "
                        f"expected={len(chapter.pages)} actual={len(image_entries)}"
                    )

                    first_page_name = chapter.pages[0].image.filename
                    assert first_page_name in archive_names, (
                        f"Live MangaDex export missed the first page. "
                        f"seed={seed} title={target.name} chapter={chapter.id} first_page={first_page_name}"
                    )

                    first_page_bytes = archive.read(first_page_name)
                    assert first_page_bytes, (
                        f"Live MangaDex export wrote an empty first page. "
                        f"seed={seed} title={target.name} chapter={chapter.id} first_page={first_page_name}"
                    )
