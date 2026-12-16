(define (problem gripper-50) (:domain gripper)
 (:objects room0 room1 ball0 ball1 ball2 ball3 ball4 left right)
 (:init (room room0) (room room1) (ball ball0) (ball ball1) (ball ball2) (ball ball3) (ball ball4) (gripper left) (free left) (gripper right) (free right) (at-robby room1) (at ball0 room0) (at ball1 room1) (at ball2 room1) (at ball3 room0) (at ball4 room0))
 (:goal (and (at ball4 room0) (at ball3 room0) (at ball1 room1) (at ball2 room0))))
