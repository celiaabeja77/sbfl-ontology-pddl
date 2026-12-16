(define (problem ferry-39) (:domain ferry)
 (:objects loc0 loc1 loc2 loc3 car0)
 (:init (location loc0) (location loc1) (location loc2) (location loc3) (car car0) (empty-ferry) (not-eq loc0 loc1) (not-eq loc0 loc2) (not-eq loc0 loc3) (not-eq loc1 loc0) (not-eq loc1 loc2) (not-eq loc1 loc3) (not-eq loc2 loc0) (not-eq loc2 loc1) (not-eq loc2 loc3) (not-eq loc3 loc0) (not-eq loc3 loc1) (not-eq loc3 loc2) (at-ferry loc2) (at car0 loc2))
 (:goal (and (at car0 loc0))))
