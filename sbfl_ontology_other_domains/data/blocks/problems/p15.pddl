(define (problem blocks-15) (:domain blocks)
 (:objects b0 b1 b2 b3 b4)
 (:init (handempty) (ontable b1) (clear b3) (on b3 b1) (ontable b0) (clear b4) (on b4 b0) (ontable b2) (clear b2))
 (:goal (and (on b3 b1) (on b2 b4))))
