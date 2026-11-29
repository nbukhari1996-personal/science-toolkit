"""Recommended external resources for each homepage category (keys: Category.slug).

Edit freely: each entry needs a name, a one-line description and a full URL. They open in
a new tab and are marked as external links.
"""

RESOURCES = {
    "mathematics": [
        {"name": "Paul's Online Math Notes",
         "description": "Clear notes and worked examples from algebra to differential equations.",
         "url": "https://tutorial.math.lamar.edu/"},
        {"name": "MIT OpenCourseWare: Mathematics",
         "description": "Free lecture notes, problem sets and exams from MIT maths courses.",
         "url": "https://ocw.mit.edu/search/?d=Mathematics"},
        {"name": "3Blue1Brown",
         "description": "Animated videos that build visual intuition for linear algebra and calculus.",
         "url": "https://www.3blue1brown.com/"},
    ],
    "physics": [
        {"name": "HyperPhysics",
         "description": "A concept map of physics, with short explanations and calculators.",
         "url": "http://hyperphysics.phy-astr.gsu.edu/hbase/index.html"},  # no https version
        {"name": "The Feynman Lectures on Physics",
         "description": "The complete lectures, free to read online.",
         "url": "https://www.feynmanlectures.caltech.edu/"},
        {"name": "MIT OpenCourseWare: Physics",
         "description": "Free lecture notes, videos and problem sets from MIT physics courses.",
         "url": "https://ocw.mit.edu/search/?d=Physics"},
    ],
    "chemistry": [
        {"name": "LibreTexts Chemistry",
         "description": "Open textbooks covering general, organic, physical and analytical chemistry.",
         "url": "https://chem.libretexts.org/"},
        {"name": "NIST Chemistry WebBook",
         "description": "Thermochemical, spectral and physical data for thousands of compounds.",
         "url": "https://webbook.nist.gov/chemistry/"},
        {"name": "PubChem",
         "description": "NIH database of chemical structures, properties, safety and literature.",
         "url": "https://pubchem.ncbi.nlm.nih.gov/"},
    ],
    "computer-science": [
        {"name": "Teach Yourself Computer Science",
         "description": "A curated self-study path through the core CS subjects.",
         "url": "https://teachyourselfcs.com/"},
        {"name": "MIT 6.006 Introduction to Algorithms",
         "description": "Lectures and problem sets on algorithms and data structures (OCW).",
         "url": "https://ocw.mit.edu/courses/6-006-introduction-to-algorithms-spring-2020/"},
        {"name": "CS50",
         "description": "Harvard's introduction to computer science and programming.",
         "url": "https://cs50.harvard.edu/x/"},
    ],
    "biology": [
        {"name": "LibreTexts Biology",
         "description": "Open textbooks from introductory biology to genetics and ecology.",
         "url": "https://bio.libretexts.org/"},
        {"name": "NCBI Bookshelf",
         "description": "Free access to biomedical and life-science books and documents.",
         "url": "https://www.ncbi.nlm.nih.gov/books/"},
        {"name": "Khan Academy Biology",
         "description": "Short lessons and practice exercises across high-school and college biology.",
         "url": "https://www.khanacademy.org/science/biology"},
    ],
    "constants": [
        {"name": "NIST CODATA Fundamental Physical Constants",
         "description": "The internationally recommended values of the physical constants.",
         "url": "https://physics.nist.gov/cuu/Constants/"},
        {"name": "NIST Physical Reference Data",
         "description": "Atomic, molecular, nuclear and spectroscopic reference data.",
         "url": "https://www.nist.gov/pml/productsservices/physical-reference-data"},
    ],
}
