(define (problem miconic-40) (:domain miconic)
 (:objects f0 f1 p0 p1 p2 p3)
 (:init (floor f0) (floor f1) (passenger p0) (passenger p1) (passenger p2) (passenger p3) (above f0 f1) (lift-at f1) (origin p0 f1) (destin p0 f0) (origin p1 f0) (destin p1 f1) (origin p2 f0) (destin p2 f1) (origin p3 f1) (destin p3 f0))
 (:goal (and (served p2) (served p1) (served p0) (served p3))))
