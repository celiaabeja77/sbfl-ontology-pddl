(define (problem blocks-45) (:domain blocks)
 (:objects b0 b1 b2 b3 b4)
 (:init (handempty) (ontable b0) (clear b1) (on b2 b0) (on b1 b2) (ontable b3) (clear b4) (on b4 b3))
 (:goal (and (on b1 b2) (on b0 b3) (on b2 b4))))
