(define (problem miconic-54) (:domain miconic)
 (:objects f0 f1 f2 f3 p0)
 (:init (floor f0) (floor f1) (floor f2) (floor f3) (passenger p0) (above f0 f1) (above f0 f2) (above f0 f3) (above f1 f2) (above f1 f3) (above f2 f3) (lift-at f1) (origin p0 f0) (destin p0 f1))
 (:goal (and (served p0))))
