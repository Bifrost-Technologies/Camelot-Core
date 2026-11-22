using System;
using System.Linq;
using DOL.Database;
using DOL.GS;
using DOL.GS.Commands;
using DOL.GS.Realm;
using NUnit.Framework;

namespace DOL.UnitTests.Gameserver
{
    [TestFixture]
    public class UT_BattlefieldCrowdProfiles
    {
        [Test]
        public void EveryRealmHasThreeDistinctSetsAndOnlyMatchingPlayerModels()
        {
            Assert.That(BattlefieldCrowdProfile.All.Count, Is.EqualTo(9));
            foreach (var realm in new[] { eRealm.Albion, eRealm.Midgard, eRealm.Hibernia })
            {
                var profiles = BattlefieldCrowdProfile.All.Where(p => p.Realm == realm).ToArray();
                Assert.That(profiles.Select(p => p.ClassName).Distinct().Count(), Is.EqualTo(3));
                var allowed = PlayerRace.AllRaces.Where(r => r.Realm == realm)
                    .SelectMany(r => new[] { (ushort)r.GetModel(eGender.Male), (ushort)r.GetModel(eGender.Female) }).ToArray();
                foreach (var profile in profiles)
                {
                    Assert.That(profile.Models.Count, Is.GreaterThanOrEqualTo(4));
                    Assert.That(profile.Models, Is.Unique);
                    Assert.That(profile.Models.All(m => m != 0 && allowed.Contains(m)), Is.True, profile.ClassName);
                }
            }
        }

        [Test]
        public void CompleteOutfitsKeepEpicModelsPlatingAndUsableWeaponSlots()
        {
            string[] parts = { "Helm", "Gloves", "Arms", "Vest", "Legs", "Boots" };
            int[] slots = { 21, 22, 28, 25, 27, 23 };
            foreach (var profile in BattlefieldCrowdProfile.All)
            {
                int lookups = 0;
                var inventory = profile.CreateInventory(id =>
                {
                    lookups++;
                    int index = Array.FindIndex(parts, part => id.EndsWith("Epic" + part, StringComparison.Ordinal));
                    return new ItemTemplate { Model = 100 + index, Item_Type = slots[index] };
                });
                Assert.That(lookups, Is.EqualTo(6));
                for (int i = 0; i < slots.Length; i++)
                {
                    var item = inventory.GetItem((eInventorySlot)slots[i]);
                    Assert.That(item.Model, Is.EqualTo(100 + i));
                    Assert.That(item.Extension, Is.EqualTo(slots[i] == 25 || slots[i] == 22 || slots[i] == 23 ? 3 : 0));
                }
                Assert.That(inventory.GetItem((eInventorySlot)26), Is.Not.Null);
                var mob = new GameNPC { Inventory = inventory };
                bool caster = inventory.GetItem(eInventorySlot.TwoHandWeapon) != null;
                mob.SwitchWeapon(caster ? GameLiving.eActiveWeaponSlot.TwoHanded : GameLiving.eActiveWeaponSlot.Standard);
                Assert.That(mob.ActiveWeaponSlot, Is.EqualTo(caster ? GameLiving.eActiveWeaponSlot.TwoHanded : GameLiving.eActiveWeaponSlot.Standard));
                if (!caster) Assert.That(inventory.GetItem(eInventorySlot.LeftHandWeapon), Is.Not.Null);
                Assert.Throws<InvalidOperationException>(() => profile.CreateInventory(id => null));
            }
        }
    }
}
