# IBM Bob Usage Guide - Fuel Truck Approach Puzzle

This document details how **IBM Bob** was utilized to design and implement the **Fuel Truck Approach Puzzle** application.

## 1. Role & Persona Definition
IBM Bob operated as a **Senior Python Desktop Developer** specializing in grid navigation puzzles, collision boundary detection, and step-by-step movement tracking in Tkinter.

## 2. Prompt Engineering Strategy
* **Grid Navigation Logic:** Instructed Bob to restrict fuel truck movement along valid grid pathways while preventing traversal through obstacle cells.
* **Victory Condition:** Checked whether the truck reaches the designated aircraft fuel port coordinate.

## 3. Iterative Refinement & Collaboration Workflow
1. **Grid Canvas:** Rendered an apron layout with tarmac cells, barriers, and aircraft nodes.
2. **Movement Bindings:** Bound arrow keys or clickable directional buttons to move the fuel truck token.
3. **Victory Detection:** Added success dialogs upon completing unobstructed routes.

## 4. Verification & Testing
Tested obstacle collision barriers and verified successful route completion triggers.