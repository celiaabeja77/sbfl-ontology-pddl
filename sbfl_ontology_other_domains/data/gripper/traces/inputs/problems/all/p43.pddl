(define (problem gripper-43) (:domain gripper)
 (:objects room0 room1 ball0 left right)
 (:init (room room0) (room room1) (ball ball0) (gripper left) (free left) (gripper right) (free right) (at-robby room0) (at ball0 room0))
 (:goal (and (at ball0 room1))))
