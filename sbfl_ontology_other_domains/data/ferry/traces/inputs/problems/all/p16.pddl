(define (problem ferry-16) (:domain ferry)
 (:objects loc0 loc1 car0)
 (:init (location loc0) (location loc1) (car car0) (empty-ferry) (not-eq loc0 loc1) (not-eq loc1 loc0) (at-ferry loc1) (at car0 loc0))
 (:goal (and (at car0 loc0))))
