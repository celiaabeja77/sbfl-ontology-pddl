(define (problem ferry-33) (:domain ferry)
 (:objects loc0 loc1 loc2 car0 car1 car2)
 (:init (location loc0) (location loc1) (location loc2) (car car0) (car car1) (car car2) (empty-ferry) (not-eq loc0 loc1) (not-eq loc0 loc2) (not-eq loc1 loc0) (not-eq loc1 loc2) (not-eq loc2 loc0) (not-eq loc2 loc1) (at-ferry loc0) (at car0 loc2) (at car1 loc1) (at car2 loc1))
 (:goal (and (at car0 loc0) (at car2 loc0) (at car1 loc0))))
