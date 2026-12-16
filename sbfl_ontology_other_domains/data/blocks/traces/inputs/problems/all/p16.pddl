(define (problem blocks-16) (:domain blocks)
 (:objects b0 b1 b2 b3 b4 b5)
 (:init (handempty) (ontable b1) (clear b2) (on b2 b1) (ontable b4) (clear b0) (on b0 b4) (ontable b5) (clear b3) (on b3 b5))
 (:goal (and (on b4 b3) (on b0 b4) (on b2 b0))))
