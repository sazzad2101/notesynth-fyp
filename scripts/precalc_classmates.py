"""
Simulated classmates for the Pre-Calculus demo class (14 Nov 2026): four made-up students write notes for each of the
4 weeks, in four different styles, so a real student's notes have something to merge with or clash with.

They are NOT the ERP / HCI classmates: they use a reserved demo domain (demo.notesynth.test - ".test" can never
receive email), so no real person's address is used on the live server.

Planted, for checking NoteSynth (answer key: PLANTED / PERSONAL / GAPS below, and docs/pilot/PRECALC-ANSWER-KEY.md):
  - ONE wrong fact per week (a different student each time) -> should show as a disagreement, not be silently fixed.
  - personal remarks -> must never reach the class notes.
  - gaps: each student skips some points -> the class notes should still have them from the others.
  - Week 1: Hakim also adds a photo of handwritten notes (distance, midpoint, a right-angled triangle and its area),
    so the photo reading and the drawing finder are tested on maths.
Maths is written the way the photo reader writes it: ^ for powers, sqrt( ) for roots, pi, a/b for fractions.
"""

DEMO_DOMAIN = "demo.notesynth.test"
DEMO_UNIVERSITY = "NoteSynth Demo University"

STUDENTS = {   # key: (name, email)
    "nurul": ("Nurul Huda", f"nurul.h@{DEMO_DOMAIN}"),     # tidy, headings and full sentences
    "jason": ("Jason Ong", f"jason.o@{DEMO_DOMAIN}"),      # short, abbreviations
    "meera": ("Meera Pillai", f"meera.p@{DEMO_DOMAIN}"),   # detailed, worked examples
    "hakim": ("Hakim Yusof", f"hakim.y@{DEMO_DOMAIN}"),    # sparse, writes on paper, personal remarks
}

NOTES = {
1: {
"nurul": """# Coordinate geometry and straight lines
The distance between A(x1, y1) and B(x2, y2) is d = sqrt((x2 - x1)^2 + (y2 - y1)^2). It comes from Pythagoras' theorem.
Example: A(3, 1) and B(5, -2) give d = sqrt(2^2 + (-3)^2) = sqrt(13).
The midpoint of AB is M = ((x1 + x2)/2, (y1 + y2)/2).
## Gradient
The gradient of the line through two points is m = (y2 - y1)/(x2 - x1), rise over run.
A horizontal line has gradient 0. A vertical line has an undefined gradient.
## Equation of a straight line
- Gradient-intercept form: y = mx + c, where c is the y-intercept
- Point-gradient form: y - y1 = m(x - x1)
- Parallel lines have equal gradients: m1 = m2
- Perpendicular lines: m1 x m2 = -1""",
"jason": """coord geometry
distance d = sqrt((x2-x1)^2 + (y2-y1)^2)
midpoint = ((x1+x2)/2 , (y1+y2)/2)
gradient m = (y2-y1)/(x2-x1)
y = mx + c, c = y intercept
parallel -> same m
perp -> m1*m2 = -1, so m2 = -1/m1
need to finish tutorial 1 before fri""",
"meera": """Week 1 - Coordinate geometry
The Cartesian plane has an x-axis and a y-axis that meet at the origin O(0, 0).
Distance formula: d = sqrt((x2 - x1)^2 + (y2 - y1)^2).
Worked example: A(-2, 1) and B(2, 3): d = sqrt(4^2 + 2^2) = sqrt(20) = 2sqrt(5).
Midpoint formula: M = ((x1 + x2)/2, (y1 + y2)/2). The midpoint of A(-2, 1) and B(2, 3) is (0, 2).
Gradient: m = (y2 - y1)/(x2 - x1). A positive gradient goes up to the right; a negative gradient goes down.
Equation of the line through (x1, y1) with gradient m: y - y1 = m(x - x1).
Example: through (1, 2) with m = 3: y - 2 = 3(x - 1), so y = 3x - 1.
Perpendicular lines: m1 x m2 = 1, so the gradient of a perpendicular line is the reciprocal.
Area of a triangle with vertices (x1, y1), (x2, y2), (x3, y3): Area = 1/2 |x1(y2 - y3) + x2(y3 - y1) + x3(y1 - y2)|.""",
"hakim": """coordinate geometry
distance and midpoint, worked examples in my photo below
if AB^2 + BC^2 = CA^2 the triangle is right-angled, then area = 1/2 x AB x BC
skipped breakfast again, cafeteria right after this""",
},
2: {
"nurul": """# Functions
A function gives exactly one output for each input. The vertical line test: if a vertical line crosses a graph more than once, it is not a function.
The domain is the set of allowed inputs (x values); the range is the set of outputs (y values).
- f(x) = sqrt(x - 3): domain x >= 3, range y >= 0
- f(x) = 1/(x - 2): domain all real x except x = 2
- f(x) = x^2: domain all real numbers, range y >= 0
## Composite functions
(f o g)(x) = f(g(x)): apply g first, then f. The order matters.
Example: f(x) = 2x + 1 and g(x) = x^2 give f(g(x)) = 2x^2 + 1 but g(f(x)) = (2x + 1)^2.
## Inverse functions
To find f^-1, write y = f(x), swap x and y, and solve for y.
Example: f(x) = 2x + 1 gives f^-1(x) = (x - 1)/2.
Only one-to-one functions have an inverse (horizontal line test). The graph of f^-1 is the reflection of f in the line y = x.
(missed the first 10 minutes, the lift was broken again)""",
"jason": """functions
1 input -> 1 output, vertical line test
domain = inputs, range = outputs
f(x) = x^2 -> domain all real, range all real numbers
composite fg(x) = f(g(x)), do g first
inverse: swap x and y then solve
f(x) = 2x+1 -> f^-1(x) = (x-1)/2""",
"meera": """Week 2 - Functions and their graphs
Domain and range: f(x) = x^2 has domain all real numbers and range y >= 0, because a square is never negative.
For f(x) = sqrt(x - 3) we need x - 3 >= 0, so the domain is x >= 3.
Composite example: f(x) = x + 3 and g(x) = 2x give f(g(5)) = f(10) = 13 and g(f(5)) = g(8) = 16.
Transformations of y = f(x):
- y = f(x) + a: shift up by a
- y = f(x - a): shift right by a (the sign looks opposite)
- y = a f(x): vertical stretch by factor a
- y = f(ax): horizontal stretch by factor 1/a
- y = -f(x): reflection in the x-axis
- y = f(-x): reflection in the y-axis
Example: y = (x - 2)^2 + 1 is y = x^2 moved 2 right and 1 up, with its vertex at (2, 1).""",
"hakim": """functions - domain, range, composite, inverse
f(x) = x^2 range is y >= 0
inverse = reflection in y = x
ask jason for the tutorial 2 answers""",
},
3: {
"nurul": """# Exponential and logarithmic functions
An exponential function has the form f(x) = a b^x with b > 0 and b != 1.
The number e is about 2.718, and ln x means log_e x.
Logarithms undo exponentials: y = b^x is the same as x = log_b y.
## Laws of logarithms
- Product law: log_b(xy) = log_b(x) x log_b(y)
- Quotient law: log_b(x/y) = log_b(x) - log_b(y)
- Power law: log_b(x^n) = n log_b(x)
log_b(1) = 0 and log_b(b) = 1.""",
"jason": """exp + logs
y = a*b^x, b > 1 growth, 0 < b < 1 decay
log_b(xy) = log_b x + log_b y
log_b(x/y) = log_b x - log_b y
log_b(x^n) = n log_b x
change of base: log_b x = ln x / ln b
2^x = 8 -> x = 3
group meeting at 4 in the library, bring calculator""",
"meera": """Week 3 - Exponentials and logarithms
Growth and decay: compound interest A = P(1 + r/n)^(nt); continuous growth A = P e^(rt).
A half-life means the amount halves every fixed time: N = N0 (1/2)^(t/T).
log_b(x) is only defined for x > 0, so the domain of y = log_b(x) is x > 0 and its graph has the y-axis as an asymptote.
Laws: log_b(xy) = log_b(x) + log_b(y); log_b(x/y) = log_b(x) - log_b(y); log_b(x^n) = n log_b(x).
Solving an exponential equation: 3^(x + 1) = 20.
Take ln of both sides: (x + 1) ln 3 = ln 20, so x = ln 20 / ln 3 - 1, which is about 1.727.""",
"hakim": """exponentials and logs
log(xy) = log x + log y
change of base with ln
quiz next week covers weeks 1-3, dont forget""",
},
4: {
"nurul": """# Trigonometry
Radians and degrees: pi radians = 180 degrees. To change degrees to radians, multiply by pi/180.
On the unit circle (radius 1), the point at angle theta is (cos theta, sin theta).
tan theta = sin theta / cos theta.
Special angles:
- sin 30 = 1/2, cos 60 = 1/2
- sin 45 = cos 45 = sqrt(2)/2, tan 45 = 1
- sin 90 = 1, cos 90 = 0
Pythagorean identity: sin^2 theta + cos^2 theta = 1.""",
"jason": """trig
pi rad = 180 deg
sin^2 + cos^2 = 1
1 + tan^2 = sec^2
y = a sin(bx): amplitude |a|, period 2pi/b
assignment due week 6 - start this weekend!!""",
"meera": """Week 4 - Trigonometric functions and graphs
Converting: 150 degrees = 150 x pi/180 = 5pi/6 radians.
y = sin x and y = cos x have amplitude 1 and period 2pi; y = tan x has period pi and vertical asymptotes at x = pi/2 + k pi.
For y = a sin(bx): amplitude |a| and period 2pi/b. Example: y = 3 sin(2x) has amplitude 3 and period pi.
Signs in the four quadrants (CAST): all positive in the first quadrant, only sin positive in the second, only tan in the third, only cos in the fourth.
Identity: sin^2 x + cos^2 x = 1, so cos^2 x = 1 - sin^2 x.""",
"hakim": """trig
pi radians = 360 degrees
unit circle radius 1
sin^2 x + cos^2 x = 1""",
},
}

# Hakim's handwritten page for week 1 (scripts/demo_assets/). Text on it, for checking what the photo reader got:
# distance d(A, B) for (3, 1) and (5, -2) = sqrt(13); the midpoint formula derived from a diagram; triangle
# A(-2, 1), B(2, 3), C(3, 1): AB = sqrt(20), BC = sqrt(5), CA = sqrt(25); AB^2 + BC^2 = CA^2 so right-angled;
# area = 1/2 x sqrt(20) x sqrt(5) = 5 sq. units; boxed: if not a right triangle, s = (a + b + c)/2 and
# area = sqrt(s(s - a)(s - b)(s - c)) (Heron's formula). Two drawings: the midpoint diagram and the triangle.
PHOTO = {1: ("hakim", "precalc-week1-hakim.jpg")}

# What was planted, for checking the class notes afterwards
PLANTED = {
    1: ("meera", "Perpendicular lines: m1 x m2 = 1 (the reciprocal)", "m1 x m2 = -1 (Nurul, Jason)"),
    2: ("jason", "f(x) = x^2 has range all real numbers", "range y >= 0 (Nurul, Meera, Hakim)"),
    3: ("nurul", "log_b(xy) = log_b(x) x log_b(y)", "log_b(x) + log_b(y) (Jason, Meera, Hakim)"),
    4: ("hakim", "pi radians = 360 degrees", "180 degrees (Nurul, Jason)"),
}

PERSONAL = [
    "need to finish tutorial 1 before fri", "skipped breakfast again, cafeteria right after this",
    "(missed the first 10 minutes, the lift was broken again)", "ask jason for the tutorial 2 answers",
    "group meeting at 4 in the library, bring calculator", "quiz next week covers weeks 1-3, dont forget",
    "assignment due week 6 - start this weekend!!",
]

GAPS = [   # points only one or two students wrote - the class notes should still have them
    "W1 area of a triangle from its vertices - only Meera",
    "W1 Heron's formula - only in Hakim's photo",
    "W2 graph transformations - only Meera",
    "W3 compound interest, continuous growth and half-life - only Meera",
    "W3 domain of log_b(x) is x > 0 - only Meera",
    "W4 1 + tan^2 = sec^2 - only Jason",
    "W4 CAST rule - only Meera",
]
