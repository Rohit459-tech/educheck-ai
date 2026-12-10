BANK = {
    "Fractions": [
        {
            "prompt": "Add 1/3 and 1/6. Show the common denominator.",
            "answer": "The common denominator is 6. 1/3 = 2/6, and 2/6 + 1/6 = 3/6 = 1/2.",
            "marks": 5,
            "rubric": "Award marks for the common denominator, the conversion, and the simplified result.",
        },
        {
            "prompt": "What is 3/4 of 20?",
            "answer": "3/4 of 20 is 15.",
            "marks": 5,
            "rubric": "Full marks for 15 with a correct method such as 20 divided by 4, times 3.",
        },
        {
            "prompt": "A student says 1/2 + 1/2 = 2/4. What is wrong, and what is the correct sum?",
            "answer": "You cannot add the denominators. 1/2 + 1/2 = 2/2 = 1.",
            "marks": 5,
            "rubric": "Marks for naming the mistake and giving the correct sum of 1.",
        },
    ],
    "Linear equations": [
        {
            "prompt": "Solve 4x + 3 = 19.",
            "answer": "Subtract 3 to get 4x = 16, then divide by 4. x = 4.",
            "marks": 5,
            "rubric": "Marks for the inverse operations and the correct value x = 4.",
        },
        {
            "prompt": "Write an equation for this statement and solve it: a number decreased by 9 is 14.",
            "answer": "x - 9 = 14, so x = 23.",
            "marks": 5,
            "rubric": "Marks for the equation and for x = 23.",
        },
        {
            "prompt": "Why do we use the inverse operation when solving an equation?",
            "answer": "An inverse operation undoes a step so the variable can stand alone while both sides stay equal.",
            "marks": 5,
            "rubric": "Full marks for explaining that both sides stay balanced while isolating the variable.",
        },
    ],
    "Photosynthesis": [
        {
            "prompt": "Name the cell part where photosynthesis happens.",
            "answer": "Photosynthesis happens in the chloroplast.",
            "marks": 5,
            "rubric": "Full marks for chloroplast.",
        },
        {
            "prompt": "Write the word equation for photosynthesis.",
            "answer": "Carbon dioxide and water, with light, produce glucose and oxygen.",
            "marks": 5,
            "rubric": "Marks for carbon dioxide, water, glucose, oxygen, and light.",
        },
        {
            "prompt": "Why can a plant not photosynthesise well in a dark cupboard?",
            "answer": "Light energy is needed to power the reaction, so a dark place stops photosynthesis.",
            "marks": 5,
            "rubric": "Full marks for linking light to the energy the reaction needs.",
        },
    ],
    "Cells": [
        {
            "prompt": "What is the job of the cell membrane?",
            "answer": "It controls what enters and leaves the cell.",
            "marks": 5,
            "rubric": "Full marks for controlling movement of substances in and out.",
        },
        {
            "prompt": "Name one difference between a plant cell and an animal cell.",
            "answer": "A plant cell has a cell wall, and a typical animal cell does not.",
            "marks": 5,
            "rubric": "Accept cell wall, chloroplast, or a large permanent vacuole.",
        },
        {
            "prompt": "Where are the instructions for the cell stored?",
            "answer": "They are stored in the nucleus, in the chromosomes.",
            "marks": 5,
            "rubric": "Full marks for nucleus.",
        },
    ],
    "Forces": [
        {
            "prompt": "A book rests on a table. Name the two forces that balance.",
            "answer": "Weight pulls the book down and the normal contact force from the table pushes up.",
            "marks": 5,
            "rubric": "Marks for weight or gravity and the upward contact force.",
        },
        {
            "prompt": "What happens to the motion of an object when the forces on it are balanced?",
            "answer": "It stays still, or it keeps moving at a steady speed in a straight line.",
            "marks": 5,
            "rubric": "Marks for rest or constant velocity.",
        },
        {
            "prompt": "Give one example of friction being useful.",
            "answer": "Friction between shoes and the ground stops us from slipping when we walk.",
            "marks": 5,
            "rubric": "Any correct useful example of friction is enough.",
        },
    ],
}


def fallback_questions(concept):
    return [
        {
            "prompt": f"Explain {concept} in two or three clear sentences.",
            "answer": f"A correct explanation of {concept} with the main idea and one classroom example.",
            "marks": 5,
            "rubric": "Full marks for a correct idea plus an example.",
        },
        {
            "prompt": f"Work through one example that uses {concept}.",
            "answer": f"A correct worked example that applies {concept}.",
            "marks": 5,
            "rubric": "The example must fit the concept and the steps must be right.",
        },
        {
            "prompt": f"Name a common mistake students make with {concept} and how to fix it.",
            "answer": f"A real mistake in {concept} and the correction a teacher would expect.",
            "marks": 5,
            "rubric": "Both the mistake and the correction are required.",
        },
    ]


def questions_for(concept):
    return BANK.get(concept) or fallback_questions(concept)
