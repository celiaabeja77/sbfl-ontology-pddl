(define (problem blocks-2) (:domain blocks)
 (:objects b0 b1 b2 b3 b4)
 (:init (handempty) (ontable b2) (clear b1) (on b3 b2) (on b1 b3) (ontable b0) (clear b4) (on b4 b0))
 (:goal (and (on b1 b2) (on b2 b0))))
