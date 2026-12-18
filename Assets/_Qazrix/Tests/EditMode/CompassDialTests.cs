using NUnit.Framework;
using Qazrix.Prototype;
using UnityEngine;

namespace Qazrix.Tests
{
    /// <summary>La brújula de la esquina: rumbos y posición de las letras.</summary>
    public sealed class CompassDialTests
    {
        [Test]
        public void Heading_IsMeasuredFromNorthClockwise()
        {
            Assert.AreEqual(0f, CompassDial.Heading(Vector3.forward), 0.01f, "+Z es el norte");
            Assert.AreEqual(90f, CompassDial.Heading(Vector3.right), 0.01f, "+X es el este");
            Assert.AreEqual(180f, CompassDial.Heading(Vector3.back), 0.01f);
            Assert.AreEqual(270f, CompassDial.Heading(Vector3.left), 0.01f);
        }

        [Test]
        public void North_IsOnTop_WhenLookingNorth_AndOnTheLeft_WhenLookingEast()
        {
            Vector2 up = CompassDial.Offset(0f, 0f, 10f);
            Assert.AreEqual(0f, up.x, 0.001f);
            Assert.AreEqual(-10f, up.y, 0.001f, "arriba es y negativa en pantalla");

            Vector2 left = CompassDial.Offset(0f, 90f, 10f);
            Assert.AreEqual(-10f, left.x, 0.001f, "mirando al este el norte queda a la izquierda");
            Assert.AreEqual(0f, left.y, 0.001f);

            Vector2 east = CompassDial.Offset(90f, 90f, 10f);
            Assert.AreEqual(-10f, east.y, 0.001f, "hacia donde se mira, siempre arriba");
        }

        [Test]
        public void Dial_SitsInTheBottomLeftCorner_ForAnyScreen()
        {
            foreach (float height in new[] { 480f, 720f, 1080f, 2160f })
            {
                float r = CompassDial.Radius(height);
                Vector2 c = CompassDial.Centre(height);
                Assert.AreEqual(CompassDial.Margin, c.x - r, 0.01f, "pegada al borde izquierdo");
                Assert.AreEqual(CompassDial.Margin, height - (c.y + r), 0.01f, "pegada al borde de abajo");
                Assert.That(r, Is.InRange(44f, 90f));
            }
        }
    }
}
