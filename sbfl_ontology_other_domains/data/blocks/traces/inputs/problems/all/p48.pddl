(define (problem blocks-48) (:domain blocks)
 (:objects b0 b1 b2 b3 b4 b5)
 (:init (handempty) (ontable b5) (clear b1) (on b4 b5) (on b3 b4) (on b1 b3) (ontable b2) (clear b0) (on b0 b2))
 (:goal (and (on b5 b4) (on b2 b3) (on b4 b1) (on b0 b2))))
