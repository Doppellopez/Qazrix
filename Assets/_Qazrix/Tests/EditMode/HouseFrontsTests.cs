using System.Collections.Generic;
using NUnit.Framework;
using Qazrix.Simulation.World;

namespace Qazrix.Tests
{
    /// <summary>Reparto de los frentes del caserío en casas de 7 a 12 m.</summary>
    public sealed class HouseFrontsTests
    {
        private static BuildingPart Box(double x0, double z0, double x1, double z1)
        {
            var part = new BuildingPart { RoofHeight = 5f };
            part.Loops.Add(new[] { new Vec2(x0, z0), new Vec2(x1, z0), new Vec2(x1, z1), new Vec2(x0, z1) });
            return part;
        }

        [Test]
        public void ALongBlock_IsSplitIntoHousesOfSevenToTwelveMetres()
        {
            var parts = new List<BuildingPart> { Box(0, 0, 60, 8) };
            List<HouseFront> houses = HouseFronts.Build(parts, (x, z) => x > 0 && x < 60 && z > 0 && z < 8);
            double total = 0;
            foreach (HouseFront house in houses)
            {
                Assert.That(house.Length, Is.InRange(7.0 - 0.01, 12.0 + 0.01));
                total += house.Length;
            }
            Assert.AreEqual(136.0, total, 0.01, "no se pierde ni se repite fachada");
            Assert.Greater(houses.Count, 11);
        }

        [Test]
        public void TheWallBetweenTwoBuildings_IsNotAFront()
        {
            var parts = new List<BuildingPart> { Box(0, 0, 10, 8), Box(10, 0, 20, 8) };
            List<FrontPiece> fronts = HouseFronts.Exposed(parts, (x, z) => x > 0 && x < 20 && z > 0 && z < 8);
            double total = 0;
            foreach (FrontPiece piece in fronts) total += piece.Length;
            Assert.AreEqual(56.0, total, 0.01, "el perímetro de fuera, sin la medianera");
        }

        [Test]
        public void Count_KeepsTheLengthInRange()
        {
            for (double length = 14; length < 200; length += 0.5)
                Assert.That(length / HouseFronts.Count(length), Is.InRange(7.0, 12.0), $"frente de {length} m");
            Assert.AreEqual(1, HouseFronts.Count(5.0), "un frente corto es una sola casa");
        }
    }
}
