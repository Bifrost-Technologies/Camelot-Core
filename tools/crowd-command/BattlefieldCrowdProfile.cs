using System;
using System.Collections.Generic;
using DOL.Database;
using DOL.GS.Realm;

namespace DOL.GS.Commands
{
    /// <summary>Realm and class-compatible appearances for temporary battlefield crowds.</summary>
    public sealed class BattlefieldCrowdProfile
    {
        private static readonly string[] Parts = { "Helm", "Gloves", "Arms", "Vest", "Legs", "Boots" };
        private static readonly int[] Slots = { 21, 22, 28, 25, 27, 23 };

        public eRealm Realm { get; }
        public string RealmName => Realm == eRealm.Albion ? "Albion" : Realm == eRealm.Midgard ? "Midgard" : "Hibernia";
        public string ClassName { get; }
        public IReadOnlyList<ushort> Models { get; }
        private readonly string templateClass;
        private readonly int weaponModel;
        private readonly bool twoHanded;
        private readonly bool shield;

        private BattlefieldCrowdProfile(eRealm realm, string className, string templateClass, int weaponModel, bool twoHanded, bool shield, params eRace[] races)
        {
            Realm = realm;
            ClassName = className;
            this.templateClass = templateClass;
            this.weaponModel = weaponModel;
            this.twoHanded = twoHanded;
            this.shield = shield;
            var models = new List<ushort>();
            foreach (var raceId in races)
            {
                var race = PlayerRace.GetRace((int)raceId);
                if (race.Realm != realm) throw new ArgumentException("Crowd race belongs to another realm.");
                foreach (var gender in new[] { eGender.Male, eGender.Female })
                    models.Add((ushort)race.GetModel(gender));
            }
            Models = models.AsReadOnly();
        }

        /// <summary>Three roles per realm, with male/female models of eligible races.</summary>
        public static IReadOnlyList<BattlefieldCrowdProfile> All { get; } = Array.AsReadOnly(new[]
        {
            new BattlefieldCrowdProfile(eRealm.Albion, "Sorcerer", "Sorceror", 19, true, false, eRace.Briton, eRace.Saracen, eRace.Avalonian, eRace.Inconnu),
            new BattlefieldCrowdProfile(eRealm.Albion, "Armsman", "Armsman", 4, false, true, eRace.Briton, eRace.Highlander, eRace.Saracen),
            new BattlefieldCrowdProfile(eRealm.Albion, "Cleric", "Cleric", 13, false, true, eRace.Briton, eRace.Highlander, eRace.Avalonian),
            new BattlefieldCrowdProfile(eRealm.Midgard, "Runemaster", "Runemaster", 327, true, false, eRace.Norseman, eRace.Dwarf, eRace.Kobold),
            new BattlefieldCrowdProfile(eRealm.Midgard, "Warrior", "Warrior", 310, false, true, eRace.Norseman, eRace.Dwarf, eRace.Troll, eRace.Kobold),
            new BattlefieldCrowdProfile(eRealm.Midgard, "Healer", "Healer", 321, false, true, eRace.Norseman, eRace.Dwarf, eRace.Frostalf),
            new BattlefieldCrowdProfile(eRealm.Hibernia, "Eldritch", "Eldritch", 468, true, false, eRace.Elf, eRace.Lurikeen),
            new BattlefieldCrowdProfile(eRealm.Hibernia, "Hero", "Hero", 446, false, true, eRace.Celt, eRace.Firbolg, eRace.Shar),
            new BattlefieldCrowdProfile(eRealm.Hibernia, "Druid", "Druid", 450, false, true, eRace.Celt, eRace.Firbolg, eRace.Sylvan)
        });

        /// <summary>Resolve a complete set once per command, before spawning any NPCs.</summary>
        public GameNpcInventoryTemplate CreateInventory(Func<string, ItemTemplate> findTemplate)
        {
            var inventory = new GameNpcInventoryTemplate();
            for (int i = 0; i < Parts.Length; i++)
            {
                string id = templateClass + "Epic" + Parts[i];
                var item = findTemplate(id);
                if (item == null || item.Model <= 0 || item.Item_Type != Slots[i])
                    throw new InvalidOperationException("Missing or invalid epic armor template: " + id);
                int extension = Slots[i] == 25 || Slots[i] == 22 || Slots[i] == 23 ? 3 : 0;
                if (!inventory.AddNPCEquipment((eInventorySlot)Slots[i], item.Model, item.Color, 0, extension))
                    throw new InvalidOperationException("Could not equip epic armor template: " + id);
            }
            inventory.AddNPCEquipment((eInventorySlot)26, 96, 0);
            inventory.AddNPCEquipment((eInventorySlot)(twoHanded ? 12 : 10), weaponModel, 0);
            if (shield)
                inventory.AddNPCEquipment((eInventorySlot)11, 59, 0);
            return inventory.CloseTemplate();
        }
    }
}
