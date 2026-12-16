(define (problem gripper-52) (:domain gripper)
 (:objects room0 room1 room2 room3 ball0 ball1 ball2 ball3 left right)
 (:init (room room0) (room room1) (room room2) (room room3) (ball ball0) (ball ball1) (ball ball2) (ball ball3) (gripper left) (free left) (gripper right) (free right) (at-robby room0) (at ball0 room2) (at ball1 room3) (at ball2 room3) (at ball3 room1))
 (:goal (and (at ball0 room1) (at ball3 room2) (at ball1 room0))))
