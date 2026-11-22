using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using DOL.Database;
using DOL.GS.PacketHandler;

namespace DOL.GS.Commands
{
    /// <summary>GM-only level-50 equipment for classic-client combat testing.</summary>
    [Cmd("&pgg", ePrivLevel.GM, "Equip level-50 epic testing gear", "/pgg : equip yourself, or the targeted player")]
    public sealed class PGGCommandHandler : AbstractCommandHandler, ICommandHandler
    {
        public static readonly string[] Parts = { "Helm", "Gloves", "Arms", "Vest", "Legs", "Boots" };
        public static readonly int[] Slots = { 21, 22, 28, 25, 27, 23, 26 };
        private static readonly PropertyInfo[] BonusValues = Enumerable.Range(1, 10).Select(i => typeof(ItemTemplate).GetProperty("Bonus" + i)).Concat(new[] { typeof(ItemTemplate).GetProperty("ExtraBonus") }).ToArray();
        private static readonly PropertyInfo[] BonusTypes = Enumerable.Range(1, 10).Select(i => typeof(ItemTemplate).GetProperty("Bonus" + i + "Type")).Concat(new[] { typeof(ItemTemplate).GetProperty("ExtraBonusType") }).ToArray();

        /// <summary>Creates a stable, versioned template ID; inventory instances retain unique database IDs.</summary>
        public static string TemplateId(int classId, string part) => "alpha_epic_" + ((eCharacterClass)classId).ToString().ToLowerInvariant() + "_v1_" + part.ToLowerInvariant();

        /// <summary>Builds normal item bonuses at the server's level-50 caps without changing combat rules.</summary>
        public static List<ItemTemplate> BuildTemplates(int classId, ItemTemplate[] armor)
        {
            if (armor.Length != 6 || armor.Any(i => i == null)) throw new ArgumentException("A complete six-piece epic set is required.");
            var items = new List<ItemTemplate>();
            for (int i = 0; i < 7; i++)
            {
                var item = i < 6 ? new ItemTemplate(armor[i]) : new ItemTemplate { Model = 326, Object_Type = 41, Item_Type = 26, Weight = 10 };
                Prepare(item, classId, i < 6 ? Parts[i] : "Cloak");
                item.Item_Type = Slots[i];
                item.Extension = (byte)(item.Item_Type == 25 || item.Item_Type == 22 || item.Item_Type == 23 ? 3 : 0);
                if (i < 6) item.DPS_AF = item.Object_Type == 32 ? 51 : 102;
                items.Add(item);
            }
            var bonuses = new List<KeyValuePair<int, int>>();
            Action<int, int> add = (type, value) => bonuses.Add(new KeyValuePair<int, int>(type, value));
            for (int stat = 1; stat <= 8; stat++) { add(stat, 101); add(200 + stat, 26); }
            for (int resist = 11; resist <= 19; resist++) { add(resist, 31); add(resist + 210, 5); }
            add(10, 200); add(10, 200); add(210, 200); // Hits: 200 base plus 200 cap increase.
            add(9, 52); add(196, 75); add(211, 50); // Flat power and percentage pool have separate caps.
            foreach (int skill in new[] { 163, 164, 167, 168, 40, 43, 49 }) add(skill, 11);
            foreach (int type in new[] { 153, 155, 173, 174, 188, 191, 197, 198, 200 }) add(type, 10);
            foreach (int type in new[] { 190, 193, 195, 199 }) add(type, 25);
            add(148, 50);
            if (bonuses.Count > items.Count * 11) throw new InvalidOperationException("Item bonus capacity exceeded.");
            for (int n = 0; n < bonuses.Count; n++) SetBonus(items[n % 7], n / 7, bonuses[n].Key, bonuses[n].Value);
            // Cloth casters and Friars can use a staff. Other classes retain their chosen weapon.
            if (armor[3].Object_Type == 32 || classId == (int)eCharacterClass.Friar)
            {
                var staff = new ItemTemplate { Item_Type = 12, Object_Type = 8, Model = 442, Hand = 1, DPS_AF = 165, SPD_ABS = 45, Type_Damage = 1, Weight = 45 };
                Prepare(staff, classId, "Staff");
                SetBonus(staff, 0, (int)eProperty.AllFocusLevels, 50);
                items.Add(staff);
            }
            return items;
        }

        private static void SetBonus(ItemTemplate item, int index, int type, int value)
        {
            BonusValues[index].SetValue(item, value);
            BonusTypes[index].SetValue(item, type);
        }

        private static void Prepare(ItemTemplate item, int classId, string part)
        {
            item.AllowUpdate = true;
            item.Id_nb = TemplateId(classId, part);
            item.Name = ((eCharacterClass)classId) + " Epic " + part + " (Alpha)";
            item.TranslationId = "";
            item.PackageID = "AlphaCombatTesting";
            item.Description = "Level-50 capped combat testing equipment.";
            item.AllowedClasses = classId.ToString();
            item.Level = item.BonusLevel = item.LevelRequirement = 50;
            item.Quality = 100;
            item.Condition = item.MaxCondition = item.Durability = item.MaxDurability = 50000;
            item.Bonus = 35;
            item.IsPickable = true;
            item.IsDropable = item.IsTradable = item.CanDropAsLoot = false;
            item.IsIndestructible = item.IsNotLosingDur = false;
            item.Price = 0;
            item.Color = item.Emblem = item.Effect = item.Flags = 0;
            item.ClassType = "";
            item.SpellID = item.SpellID1 = item.ProcSpellID = item.ProcSpellID1 = item.PoisonSpellID = 0;
            item.Charges = item.MaxCharges = item.Charges1 = item.MaxCharges1 = item.PoisonCharges = item.PoisonMaxCharges = 0;
            item.CanUseEvery = item.ProcChance = 0;
            item.MaxCount = item.PackSize = 1;
            for (int i = 0; i < 11; i++) SetBonus(item, i, 0, 0);
        }

        public void OnCommand(GameClient client, string[] args)
        {
            var player = client.Player.TargetObject as GamePlayer ?? client.Player;
            if (player.Level != 50 || player.InCombat || !player.IsAlive) { Tell(client, "Use /pgg on a living, out-of-combat level-50 player."); return; }
            string className = ((eCharacterClass)player.CharacterClass.ID).ToString();
            if (className == "Sorcerer") className = "Sorceror";
            var armor = Parts.Select(part => GameServer.Database.FindObjectByKey<ItemTemplate>(className + "Epic" + part)).ToArray();
            if (armor.Any(item => item == null)) { Tell(client, "This class has no complete epic armor set in ItemTemplate. Equipment was not changed."); return; }
            try
            {
                var templates = BuildTemplates(player.CharacterClass.ID, armor);
                for (int i = 0; i < templates.Count; i++)
                {
                    var existing = GameServer.Database.FindObjectByKey<ItemTemplate>(templates[i].Id_nb);
                    if (existing != null) templates[i] = existing;
                    else if (!GameServer.Database.AddObject(templates[i])) throw new InvalidOperationException("Could not persist a testing template.");
                }
                lock (player.Inventory)
                {
                    var replacements = templates.Where(t => player.Inventory.GetItem((eInventorySlot)t.Item_Type)?.Id_nb != t.Id_nb).ToList();
                    int required = replacements.Count(t => player.Inventory.GetItem((eInventorySlot)t.Item_Type) != null);
                    var free = Enumerable.Range(40, 40).Where(slot => player.Inventory.GetItem((eInventorySlot)slot) == null).ToList();
                    if (free.Count < required) { Tell(client, "Make room in the backpack for your existing equipment first."); return; }
                    var added = new List<InventoryItem>();
                    var moved = new List<KeyValuePair<int, int>>();
                    player.Inventory.BeginChanges();
                    try
                    {
                        foreach (var template in replacements)
                        {
                            int slot = template.Item_Type;
                            if (player.Inventory.GetItem((eInventorySlot)slot) != null)
                            {
                                int destination = free[0]; free.RemoveAt(0);
                                if (!player.Inventory.MoveItem((eInventorySlot)slot, (eInventorySlot)destination, 1)) throw new InvalidOperationException("Could not preserve existing equipment.");
                                moved.Add(new KeyValuePair<int, int>(slot, destination));
                            }
                            var item = GameInventoryItem.Create(template);
                            if (!player.Inventory.AddItem((eInventorySlot)slot, item)) throw new InvalidOperationException("Could not add equipment.");
                            added.Add(item);
                        }
                        if (templates.Any(t => t.Item_Type == 12)) player.SwitchWeapon(GameLiving.eActiveWeaponSlot.TwoHanded);
                        player.SaveIntoDatabase();
                    }
                    catch
                    {
                        bool restored = true;
                        foreach (var item in added) restored &= player.Inventory.RemoveItem(item);
                        foreach (var move in moved.AsEnumerable().Reverse()) restored &= player.Inventory.MoveItem((eInventorySlot)move.Value, (eInventorySlot)move.Key, 1);
                        if (!restored) Tell(client, "Equipment recovery failed. Stop testing and inspect the inventory before retrying.");
                        throw;
                    }
                    finally { player.Inventory.CommitChanges(); }
                }
                Tell(client, "Epic testing equipment equipped. Existing gear was preserved in the backpack.");
            }
            catch (Exception exception)
            {
                log4net.LogManager.GetLogger(typeof(PGGCommandHandler)).Error("Player testing gear could not be equipped.", exception);
                Tell(client, "Could not equip the set. Check the server log.");
            }
        }

        private static void Tell(GameClient client, string message) => client.Out.SendMessage(message, eChatType.CT_System, eChatLoc.CL_SystemWindow);
    }
}
