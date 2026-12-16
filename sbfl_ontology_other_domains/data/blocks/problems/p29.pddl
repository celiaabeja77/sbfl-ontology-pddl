(define (problem blocks-29) (:domain blocks)
 (:objects b0 b1 b2 b3 b4)
 (:init (handempty) (ontable b3) (clear b1) (on b4 b3) (on b0 b4) (on b2 b0) (on b1 b2))
 (:goal (and (on b4 b1) (on b2 b0) (on b0 b3))))
