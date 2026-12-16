# Preliminary optimization on M1_test1

The initial feasibility run used the same binary straight-through formulation, simulator, objective definitions, mask dimensions and scoring routine as the final experiment. The initial logit magnitude was constant throughout the mask. Neither strategy improved the starting binary geometry. The traces quantify the loss increase after the fourth update. The archived pilot scores are excluded from the final pooled table.

The preliminary settings can be reproduced in a separate copy of the experiment by setting `STEPS = 24`, replacing the signed-distance initialization with `z = torch.where(t >= .5, .45, -.45).requires_grad_()` and removing the two scheduler statements. The Adam learning rate remains fixed at 0.14. Only M1_test1 was used for this trial.
