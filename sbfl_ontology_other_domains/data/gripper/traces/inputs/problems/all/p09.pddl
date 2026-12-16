(define (problem gripper-9) (:domain gripper)
 (:objects room0 room1 room2 room3 ball0 ball1 ball2 left right)
 (:init (room room0) (room room1) (room room2) (room room3) (ball ball0) (ball ball1) (ball ball2) (gripper left) (free left) (gripper right) (free right) (at-robby room0) (at ball0 room0) (at ball1 room1) (at ball2 room3))
 (:goal (and (at ball2 room1) (at ball1 room3))))
