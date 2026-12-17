# Credits

BiSFinder is free software under the GNU General Public License, version 3 or later (see `LICENSE`).

It is built on data from these GPL-3.0 projects. Thank you to their authors.

| Data | From | License |
| --- | --- | --- |
| Stat weights for every talent tree (`Data/Weights.lua`) | **OneForAll** by Smoergi, which takes them from **Geared Forever 1.5** by fistedwaffles05 | GPL-3.0-or-later / GPL-3.0 |
| Dungeon loot, quest rewards, crafting recipes, reputation rewards, item sets, the pre-raid BiS item lists and the Bind on Equip list (`Data/Sources.lua`) | **OneForAll** by Smoergi | GPL-3.0-or-later |
| Recipe sources, reagents, quest givers and their places for the plan (`Data/Details.lua`) | **OneForAll** by Smoergi | GPL-3.0-or-later |
| Item, quest and NPC data: quest checks, vendors, drops (`Data/Sources.lua`) | **QuestieDB** (code: Logonz; data: Muehe, TheCrux (BreakBB), Drejjmit, Dyaxler, Cheeq, TechnoHunter, Yttrium and everyone else) | GPL-3.0 |

## Libraries

These libraries are included unchanged, each under its own license: **LibStub** (public domain),
**CallbackHandler-1.0**, **LibDataBroker-1.1** and **LibDBIcon-1.0** (the minimap button).

## Item sources

Some item sources (new quest rewards, reputation and vendor items, the Tier 1 tokens) were checked by hand against
public WoW Forever item databases and guides.

Which items roll a random suffix, and which suffixes (`Data/Suffixes.lua`), comes from the WoW Forever client's own
tables.

With **Auctionator** installed, BiSFinder reads which gear its auction house scans saw, and the last price.

BiSFinder does not need any of these addons to run: the data it uses is part of BiSFinder.
