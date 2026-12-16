(define (problem blocks-27) (:domain blocks)
 (:objects b0 b1 b2 b3 b4)
 (:init (handempty) (ontable b4) (clear b1) (on b1 b4) (ontable b2) (clear b3) (on b3 b2) (ontable b0) (clear b0))
 (:goal (and (on b0 b4) (on b1 b2) (on b2 b3))))
