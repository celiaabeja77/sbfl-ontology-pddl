(define (problem gripper-10) (:domain gripper)
 (:objects room0 room1 room2 ball0 left right)
 (:init (room room0) (room room1) (room room2) (ball ball0) (gripper left) (free left) (gripper right) (free right) (at-robby room1) (at ball0 room1))
 (:goal (and (at ball0 room2))))
