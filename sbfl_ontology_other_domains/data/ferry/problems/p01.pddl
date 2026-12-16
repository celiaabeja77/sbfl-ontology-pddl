(define (problem ferry-1) (:domain ferry)
 (:objects loc0 loc1 loc2 loc3 loc4 car0 car1 car2)
 (:init (location loc0) (location loc1) (location loc2) (location loc3) (location loc4) (car car0) (car car1) (car car2) (empty-ferry) (not-eq loc0 loc1) (not-eq loc0 loc2) (not-eq loc0 loc3) (not-eq loc0 loc4) (not-eq loc1 loc0) (not-eq loc1 loc2) (not-eq loc1 loc3) (not-eq loc1 loc4) (not-eq loc2 loc0) (not-eq loc2 loc1) (not-eq loc2 loc3) (not-eq loc2 loc4) (not-eq loc3 loc0) (not-eq loc3 loc1) (not-eq loc3 loc2) (not-eq loc3 loc4) (not-eq loc4 loc0) (not-eq loc4 loc1) (not-eq loc4 loc2) (not-eq loc4 loc3) (at-ferry loc3) (at car0 loc4) (at car1 loc1) (at car2 loc0))
 (:goal (and (at car0 loc1) (at car2 loc0))))
