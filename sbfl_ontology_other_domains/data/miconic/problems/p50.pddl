(define (problem miconic-50) (:domain miconic)
 (:objects f0 f1 f2 p0 p1 p2 p3)
 (:init (floor f0) (floor f1) (floor f2) (passenger p0) (passenger p1) (passenger p2) (passenger p3) (above f0 f1) (above f0 f2) (above f1 f2) (lift-at f0) (origin p0 f2) (destin p0 f0) (origin p1 f1) (destin p1 f0) (origin p2 f1) (destin p2 f0) (origin p3 f2) (destin p3 f1))
 (:goal (and (served p3) (served p1) (served p2) (served p0))))
