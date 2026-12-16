(define (problem ferry-50) (:domain ferry)
 (:objects loc0 loc1 car0)
 (:init (location loc0) (location loc1) (car car0) (empty-ferry) (not-eq loc0 loc1) (not-eq loc1 loc0) (at-ferry loc0) (at car0 loc1))
 (:goal (and (at car0 loc1))))
