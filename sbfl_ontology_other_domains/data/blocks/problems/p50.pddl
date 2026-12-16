(define (problem blocks-50) (:domain blocks)
 (:objects b0 b1 b2 b3 b4 b5)
 (:init (handempty) (ontable b1) (clear b1) (ontable b4) (clear b2) (on b2 b4) (ontable b3) (clear b0) (on b0 b3) (ontable b5) (clear b5))
 (:goal (and (on b1 b5))))
