(define (problem blocks-13) (:domain blocks)
 (:objects b0 b1 b2 b3 b4)
 (:init (handempty) (ontable b0) (clear b3) (on b4 b0) (on b1 b4) (on b3 b1) (ontable b2) (clear b2))
 (:goal (and (on b3 b2))))
