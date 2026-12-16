(define (problem gripper-25) (:domain gripper)
 (:objects room0 room1 room2 ball0 ball1 ball2 left right)
 (:init (room room0) (room room1) (room room2) (ball ball0) (ball ball1) (ball ball2) (gripper left) (free left) (gripper right) (free right) (at-robby room2) (at ball0 room2) (at ball1 room1) (at ball2 room1))
 (:goal (and (at ball0 room1) (at ball2 room1))))
