(define (problem ferry-25) (:domain ferry)
 (:objects loc0 loc1 car0 car1)
 (:init (location loc0) (location loc1) (car car0) (car car1) (empty-ferry) (not-eq loc0 loc1) (not-eq loc1 loc0) (at-ferry loc0) (at car0 loc0) (at car1 loc0))
 (:goal (and (at car0 loc1) (at car1 loc1))))
