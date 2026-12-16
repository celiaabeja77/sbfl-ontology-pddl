(define (problem blocks-31) (:domain blocks)
 (:objects b0 b1 b2 b3 b4)
 (:init (handempty) (ontable b2) (clear b3) (on b0 b2) (on b3 b0) (ontable b1) (clear b4) (on b4 b1))
 (:goal (and (on b1 b4))))
