(define (problem miconic-29) (:domain miconic)
 (:objects f0 f1 f2 f3 f4 p0)
 (:init (floor f0) (floor f1) (floor f2) (floor f3) (floor f4) (passenger p0) (above f0 f1) (above f0 f2) (above f0 f3) (above f0 f4) (above f1 f2) (above f1 f3) (above f1 f4) (above f2 f3) (above f2 f4) (above f3 f4) (lift-at f4) (origin p0 f1) (destin p0 f3))
 (:goal (and (served p0))))
