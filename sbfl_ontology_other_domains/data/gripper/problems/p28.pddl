(define (problem gripper-28) (:domain gripper)
 (:objects room0 room1 ball0 ball1 left right)
 (:init (room room0) (room room1) (ball ball0) (ball ball1) (gripper left) (free left) (gripper right) (free right) (at-robby room0) (at ball0 room1) (at ball1 room1))
 (:goal (and (at ball1 room0) (at ball0 room0))))
