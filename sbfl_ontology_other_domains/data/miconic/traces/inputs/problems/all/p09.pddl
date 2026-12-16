(define (problem miconic-9) (:domain miconic)
 (:objects f0 f1 f2 f3 p0 p1)
 (:init (floor f0) (floor f1) (floor f2) (floor f3) (passenger p0) (passenger p1) (above f0 f1) (above f0 f2) (above f0 f3) (above f1 f2) (above f1 f3) (above f2 f3) (lift-at f0) (origin p0 f3) (destin p0 f0) (origin p1 f3) (destin p1 f1))
 (:goal (and (served p1))))
