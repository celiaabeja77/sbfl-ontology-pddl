(define (problem gripper-35) (:domain gripper)
 (:objects room0 room1 room2 room3 ball0 left right)
 (:init (room room0) (room room1) (room room2) (room room3) (ball ball0) (gripper left) (free left) (gripper right) (free right) (at-robby room0) (at ball0 room2))
 (:goal (and (at ball0 room0))))
