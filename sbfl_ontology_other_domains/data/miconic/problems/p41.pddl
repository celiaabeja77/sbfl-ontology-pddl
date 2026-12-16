(define (problem miconic-41) (:domain miconic)
 (:objects f0 f1 p0 p1 p2)
 (:init (floor f0) (floor f1) (passenger p0) (passenger p1) (passenger p2) (above f0 f1) (lift-at f0) (origin p0 f1) (destin p0 f0) (origin p1 f1) (destin p1 f0) (origin p2 f1) (destin p2 f0))
 (:goal (and (served p2) (served p0))))
