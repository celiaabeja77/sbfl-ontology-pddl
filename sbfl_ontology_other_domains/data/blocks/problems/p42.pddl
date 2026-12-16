(define (problem blocks-42) (:domain blocks)
 (:objects b0 b1 b2 b3 b4)
 (:init (handempty) (ontable b1) (clear b2) (on b0 b1) (on b3 b0) (on b2 b3) (ontable b4) (clear b4))
 (:goal (and (on b0 b3))))
