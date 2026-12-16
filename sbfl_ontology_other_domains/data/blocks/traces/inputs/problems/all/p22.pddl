(define (problem blocks-22) (:domain blocks)
 (:objects b0 b1 b2 b3)
 (:init (handempty) (ontable b2) (clear b1) (on b3 b2) (on b1 b3) (ontable b0) (clear b0))
 (:goal (and (on b0 b3))))
