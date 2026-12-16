(define (problem miconic-52) (:domain miconic)
 (:objects f0 f1 f2 f3 p0 p1 p2 p3)
 (:init (floor f0) (floor f1) (floor f2) (floor f3) (passenger p0) (passenger p1) (passenger p2) (passenger p3) (above f0 f1) (above f0 f2) (above f0 f3) (above f1 f2) (above f1 f3) (above f2 f3) (lift-at f1) (origin p0 f0) (destin p0 f2) (origin p1 f3) (destin p1 f0) (origin p2 f1) (destin p2 f3) (origin p3 f1) (destin p3 f0))
 (:goal (and (served p1) (served p0) (served p2) (served p3))))
