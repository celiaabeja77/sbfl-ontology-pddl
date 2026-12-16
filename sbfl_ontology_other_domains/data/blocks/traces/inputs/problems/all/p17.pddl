(define (problem blocks-17) (:domain blocks)
 (:objects b0 b1 b2 b3 b4)
 (:init (handempty) (ontable b0) (clear b2) (on b3 b0) (on b4 b3) (on b2 b4) (ontable b1) (clear b1))
 (:goal (and (on b0 b2))))
