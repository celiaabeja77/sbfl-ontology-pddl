(define (problem miconic-27) (:domain miconic)
 (:objects f0 f1 f2 f3 f4 f5 p0 p1 p2)
 (:init (floor f0) (floor f1) (floor f2) (floor f3) (floor f4) (floor f5) (passenger p0) (passenger p1) (passenger p2) (above f0 f1) (above f0 f2) (above f0 f3) (above f0 f4) (above f0 f5) (above f1 f2) (above f1 f3) (above f1 f4) (above f1 f5) (above f2 f3) (above f2 f4) (above f2 f5) (above f3 f4) (above f3 f5) (above f4 f5) (lift-at f5) (origin p0 f3) (destin p0 f5) (origin p1 f1) (destin p1 f3) (origin p2 f5) (destin p2 f2))
 (:goal (and (served p2) (served p1) (served p0))))
