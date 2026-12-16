(define (problem gripper-42) (:domain gripper)
 (:objects room0 room1 room2 ball0 ball1 ball2 left right)
 (:init (room room0) (room room1) (room room2) (ball ball0) (ball ball1) (ball ball2) (gripper left) (free left) (gripper right) (free right) (at-robby room1) (at ball0 room2) (at ball1 room0) (at ball2 room0))
 (:goal (and (at ball1 room0))))
