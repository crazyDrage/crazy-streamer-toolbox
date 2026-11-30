from streamer_toolbox.core.learn import dice_practice
from streamer_toolbox.core.learn.practice import Practice

DICE = Practice(dice_practice.NAME, "Roll a dice", dice_practice.new_practice_flow, dice_practice.dice_steps,
                dice_practice.DONE, frozenset(dice_practice.BOXES))
PRACTICES = {p.name: p for p in (DICE,)}  # flow name → its practice (a topic's `practice = "<flow name>"`)
