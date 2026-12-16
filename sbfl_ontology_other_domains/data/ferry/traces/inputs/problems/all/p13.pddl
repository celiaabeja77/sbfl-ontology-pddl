(define (problem ferry-13) (:domain ferry)
 (:objects loc0 loc1 car0 car1 car2 car3 car4)
 (:init (location loc0) (location loc1) (car car0) (car car1) (car car2) (car car3) (car car4) (empty-ferry) (not-eq loc0 loc1) (not-eq loc1 loc0) (at-ferry loc0) (at car0 loc1) (at car1 loc1) (at car2 loc1) (at car3 loc0) (at car4 loc1))
 (:goal (and (at car1 loc1) (at car4 loc0) (at car0 loc1))))
