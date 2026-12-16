(define (problem blocks-26) (:domain blocks)
 (:objects b0 b1 b2 b3 b4)
 (:init (handempty) (ontable b4) (clear b3) (on b1 b4) (on b2 b1) (on b3 b2) (ontable b0) (clear b0))
 (:goal (and (on b4 b3))))
