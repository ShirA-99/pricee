# APPENDIX G: CODE LISTINGS

This appendix lists the four source files at the centre of Pricee, in full, as they are in the repository. The complete source code (backend, client, evaluation and these report scripts) is in the project repository at https://github.com/ShirA-99/pricee and on the submitted media.

## G.1 MATCH SCORING AND RULES

::include backend/app/matching/scorer.py caption="Code G.1: backend/app/matching/scorer.py"

## G.2 LANDED-COST ENGINE

::include backend/app/cost/landed.py caption="Code G.2: backend/app/cost/landed.py"

## G.3 COMPARISON SERVICE

::include backend/app/services/comparison.py caption="Code G.3: backend/app/services/comparison.py"

## G.4 MARKETPLACE GOVERNOR

::include backend/app/adapters/governor.py caption="Code G.4: backend/app/adapters/governor.py"
