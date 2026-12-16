(define (problem ferry-34) (:domain ferry)
 (:objects loc0 loc1 loc2 loc3 car0 car1 car2 car3)
 (:init (location loc0) (location loc1) (location loc2) (location loc3) (car car0) (car car1) (car car2) (car car3) (empty-ferry) (not-eq loc0 loc1) (not-eq loc0 loc2) (not-eq loc0 loc3) (not-eq loc1 loc0) (not-eq loc1 loc2) (not-eq loc1 loc3) (not-eq loc2 loc0) (not-eq loc2 loc1) (not-eq loc2 loc3) (not-eq loc3 loc0) (not-eq loc3 loc1) (not-eq loc3 loc2) (at-ferry loc2) (at car0 loc3) (at car1 loc2) (at car2 loc0) (at car3 loc1))
 (:goal (and (at car2 loc3) (at car1 loc2) (at car3 loc1) (at car0 loc0))))
