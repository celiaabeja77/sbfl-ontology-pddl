(define (problem miconic-22) (:domain miconic)
 (:objects f0 f1 f2 p0)
 (:init (floor f0) (floor f1) (floor f2) (passenger p0) (above f0 f1) (above f0 f2) (above f1 f2) (lift-at f1) (origin p0 f1) (destin p0 f0))
 (:goal (and (served p0))))
