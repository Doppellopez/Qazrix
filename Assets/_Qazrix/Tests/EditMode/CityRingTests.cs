using NUnit.Framework;
using Qazrix.Simulation.World;

namespace Qazrix.Tests.EditMode
{
    public sealed class CityRingTests
    {
        [Test]
        public void TheOldTownIsInside_AndThePlazaMayorAndTheOutskirtsAreNot()
        {
            Assert.IsTrue(CityRing.Contains(121, 9), "Santa María está dentro");
            Assert.IsTrue(CityRing.Contains(104, -91), "San Jorge está dentro");
            Assert.IsFalse(CityRing.Contains(20, 75), "la plaza Mayor queda fuera de la muralla, junto al Arco de la Estrella");
            Assert.IsFalse(CityRing.Contains(300, 0), "el este queda fuera");
            Assert.IsFalse(CityRing.Contains(-200, -100), "el oeste queda fuera");
            Assert.IsFalse(CityRing.Contains(80, -300), "el sur queda fuera");
        }

        [Test]
        public void TheMargin_KeepsPointsAwayFromTheWall()
        {
            // El Arco del Cristo (210, -102) está en la muralla: dentro de un margen de 10 m no cuenta.
            Assert.IsFalse(CityRing.Contains(208, -102, 10));
            Assert.IsTrue(CityRing.Contains(120, -60, 10));
        }
    }
}
