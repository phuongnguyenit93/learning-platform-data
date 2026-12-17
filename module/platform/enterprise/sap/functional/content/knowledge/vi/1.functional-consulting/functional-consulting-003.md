# Chuyển yêu cầu kinh doanh thành quy tắc xử lý, dữ liệu và kết quả mong đợi

Một yêu cầu như “kiểm soát mua hàng chặt hơn” chưa đủ để cấu hình và kiểm thử trên SAP. Người thực hiện chưa biết phải kiểm soát ở bước nào, so sánh những dữ liệu nào, xử lý sai lệch ra sao và dùng bằng chứng gì để xác nhận hệ thống đã làm đúng.

Trong vai trò SAP functional, nhiệm vụ của bạn là biến cách nói của người dùng thành một mô tả nghiệp vụ có thể thực hiện và kiểm chứng. Mô tả đó phải nối được ba thành phần: **quy tắc xử lý**, **dữ liệu làm căn cứ** và **kết quả mong đợi**. Khi quy trình đi qua tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất hoặc logistics, mối nối này còn phải giữ được tính nhất quán giữa các phân hệ.

Bài học sử dụng một tình huống mua hàng nhập kho để minh họa đầy đủ. Các mã tổ chức, số liệu và quy tắc kiểm soát trong tình huống là giả định học tập; chúng không mô tả cấu hình mặc định của mọi hệ thống SAP.

## 1. Phân biệt mục tiêu, yêu cầu và giải pháp

Ba phát biểu sau nằm ở ba mức khác nhau:

| Mức | Ví dụ | Cần làm rõ thêm |
|---|---|---|
| Mục tiêu kinh doanh | Giảm hóa đơn thanh toán vượt lượng hàng đã nhận | Sai lệch hiện tại xảy ra ở đâu, tác động nào cần giảm? |
| Yêu cầu nghiệp vụ | Khi ghi nhận hóa đơn tham chiếu đơn mua, lượng lập hóa đơn không vượt lượng đã nhận còn chưa được lập hóa đơn | Đơn vị tính, phạm vi cộng dồn, ngoại lệ và trạng thái xử lý |
| Phương án thực hiện | Thiết lập kiểm soát tại bước ghi nhận hóa đơn, hoặc bổ sung cơ chế xử lý phù hợp sau khi đánh giá chức năng đang có | Khả năng chuẩn, thiết kế hiện tại, tác động liên phân hệ và kiểm thử |

Functional không nên đi thẳng từ mục tiêu sang một trường cấu hình hoặc một chương trình tùy chỉnh. Nếu chưa hiểu quy tắc, bạn có thể tạo đúng màn hình người dùng yêu cầu nhưng vẫn để lọt tình huống gây sai lệch.

Ví dụ, “thêm trường lý do” không tự bảo đảm rằng hóa đơn vượt lượng sẽ bị chặn. Cần xác định lý do đó chỉ là thông tin tham khảo, là điều kiện gửi phê duyệt, hay cho phép một người có thẩm quyền thực hiện ngoại lệ. Mỗi cách hiểu tạo ra hành vi khác nhau.

Một yêu cầu đủ rõ phải trả lời được:

- Sự kiện nào kích hoạt kiểm tra và áp dụng cho những đối tượng nào?
- Dữ liệu nào là căn cứ, được lấy tại thời điểm nào?
- Công thức hoặc điều kiện quyết định là gì?
- Khi đạt và không đạt, hệ thống phải tạo ra trạng thái nào?
- Chứng từ, số lượng, giá trị và bút toán nào được phép phát sinh?
- Ai quyết định ngoại lệ, và người kiểm thử sẽ chứng minh kết quả bằng gì?

## 2. Từ câu nói của người dùng đến các quyết định nghiệp vụ

Giả sử bộ phận kế toán nói:

> Chỉ cho lập hóa đơn đúng hàng đã nhận, đừng để công nợ bị ghi thừa.

Câu này chứa nhiều chỗ chưa xác định. “Đúng” có thể là đúng số lượng, đúng giá, đúng thuế hoặc đúng tổng tiền. “Hàng đã nhận” có thể là số lượng trên phiếu giao hàng của nhà cung cấp, lượng nhập kho đã ghi sổ, hoặc lượng đã qua một bước chấp nhận chất lượng. “Lập hóa đơn” có thể là lưu nháp, ghi nhận kế toán hoặc cho phép thanh toán.

Functional cần chuyển từng chỗ chưa rõ thành một quyết định có người chịu trách nhiệm.

| Điểm cần quyết định | Câu hỏi nghiệp vụ | Kết quả cần ghi nhận |
|---|---|---|
| Điểm kiểm soát | Kiểm tra khi lưu nháp, khi ghi sổ hay trước thanh toán? | Sự kiện và trạng thái đích |
| Căn cứ số lượng | Lượng nhận nào được tính là hợp lệ? | Loại nghiệp vụ nhận hàng được tính, cách xử lý hủy và trả hàng |
| Phạm vi cộng dồn | So sánh theo từng dòng đơn mua hay toàn bộ nhà cung cấp? | Khóa đối chiếu cụ thể |
| Hóa đơn trước đó | Hóa đơn đã ghi sổ và hóa đơn nháp có cùng làm giảm lượng còn lại không? | Quy tắc tính và cơ chế tránh sử dụng trùng lượng |
| Giá | Có chấp nhận chênh lệch giá không? | Nguồn giá, ngưỡng và cách xử lý |
| Ngoại lệ | Ai được chấp nhận sai lệch và chấp nhận bằng cách nào? | Quyền, bằng chứng và luồng xử lý |
| Kế toán | Trường hợp bị chặn có được tạo bút toán không? | Tác động tài chính được phép và bị cấm |

Không cần buộc người dùng trả lời bằng tên trường kỹ thuật. Hãy dùng ngôn ngữ hoạt động của họ, sau đó functional ánh xạ câu trả lời sang đối tượng, trường, trạng thái và cơ chế thực hiện trong hệ thống cụ thể.

Nếu hai bộ phận trả lời khác nhau, đó là một quyết định nghiệp vụ chưa thống nhất. Ví dụ, kho muốn cho phép lập hóa đơn theo phiếu giao hàng, còn kế toán yêu cầu chỉ dựa trên chứng từ nhập kho đã ghi sổ. Không nên che mâu thuẫn bằng một giả định cấu hình. Ghi rõ hai phương án, tác động và người có quyền chốt.

## 3. Viết một quy tắc có thể kiểm thử

Một quy tắc nên mô tả một quyết định chính. Có thể dùng cấu trúc sau:

```text
Mã quy tắc:
Mục đích:
Phạm vi áp dụng:
Sự kiện kích hoạt:
Điều kiện trước:
Dữ liệu đầu vào và nguồn:
Điều kiện hoặc công thức:
Kết quả khi đạt:
Kết quả khi không đạt:
Ngoại lệ và người phê duyệt:
Bằng chứng kiểm thử:
```

Không nhất thiết mọi trường đều phải dài. Điều quan trọng là không bỏ trống một quyết định ảnh hưởng trực tiếp đến kết quả.

Ví dụ phát biểu chưa đủ rõ:

> Không cho hóa đơn vượt quá số lượng cho phép.

Phát biểu có thể kiểm thử:

> Tại thời điểm yêu cầu ghi sổ hóa đơn mua hàng, với từng dòng tham chiếu đơn mua thuộc phạm vi áp dụng, hệ thống đối chiếu số lượng hóa đơn hiện tại đã quy đổi về đơn vị kiểm soát với lượng nhận hợp lệ còn chưa được lập hóa đơn của chính dòng đơn mua đó. Nếu số lượng hiện tại lớn hơn lượng còn lại thì không ghi sổ hóa đơn, không tạo bút toán kế toán và hiển thị dòng có sai lệch cùng lượng còn được phép lập hóa đơn.

Phát biểu thứ hai vẫn cần quy định cách tính “lượng nhận hợp lệ”, đơn vị kiểm soát và các ngoại lệ. Tuy nhiên, người kiểm thử đã biết sự kiện cần thực hiện và các dấu hiệu phải quan sát.

### 3.1. Công thức phải đi kèm định nghĩa

Với một phạm vi đơn giản chỉ có nhập hàng, hóa đơn và hủy các chứng từ tương ứng:

```text
Q_nhận_ròng = Tổng lượng nhập hợp lệ - Tổng lượng nhập đã bị hủy

Q_đã_lập_ròng = Tổng lượng hóa đơn đã ghi sổ
                 - Tổng lượng hóa đơn đã được hủy tương ứng

Q_còn_được_lập = Q_nhận_ròng - Q_đã_lập_ròng

Chấp nhận về lượng khi:
0 < Q_hóa_đơn_hiện_tại <= Q_còn_được_lập
```

Công thức này chỉ có nghĩa khi:

- Các số lượng đã được quy đổi về cùng đơn vị kiểm soát.
- Các dòng được đối chiếu theo cùng khóa tham chiếu.
- Mỗi chứng từ và chứng từ hủy được tính một lần.
- Thời điểm đọc dữ liệu và thời điểm ghi sổ không cho phép hai lần xử lý sử dụng cùng một lượng còn lại.
- Trả hàng, giấy báo giảm, điều chỉnh chỉ có giá trị và các nghiệp vụ khác được định nghĩa riêng nếu nằm trong phạm vi.

Không được tự coi mọi chứng từ giảm giá trị là một chứng từ làm giảm số lượng. Một khoản điều chỉnh tiền không thay đổi lượng có thể cần cách đối chiếu khác hoàn toàn.

Nếu kết quả tính lượng còn lại âm, đó là dấu hiệu dữ liệu hoặc chuỗi nghiệp vụ cần điều tra. Việc tự đổi số âm thành số không có thể che mất sai lệch. Đặc tả phải nêu phản ứng mong muốn: dừng xử lý, cảnh báo và chuyển người phụ trách đối chiếu, hoặc một hành vi đã được nghiệp vụ chấp thuận.

### 3.2. Ngưỡng phải xác định được điểm bằng

Một quy tắc dung sai độc lập có thể được mô tả như sau:

```text
Cho phép khi đồng thời thỏa mãn:
|Chênh lệch giá trị| <= 300.000 VND
và
|Chênh lệch giá trị| / Giá trị tham chiếu <= 2%
```

Phải làm rõ “đồng thời”, thay vì chỉ ghi “dung sai 300.000 VND, 2%”. Với giá trị tham chiếu 10.000.000 VND, chênh lệch 250.000 VND thỏa ngưỡng tiền nhưng vượt ngưỡng tỷ lệ, nên không đạt quy tắc trên.

Cần bổ sung cách xử lý khi giá trị tham chiếu bằng không, quy tắc làm tròn và việc so sánh trước hay sau làm tròn. Ngưỡng này chỉ là ví dụ về cách viết yêu cầu, không được tự mang sang tình huống mua hàng ở phần sau, nơi giá phải khớp chính xác theo giả định đã chọn.

## 4. Xác định dữ liệu làm căn cứ

Một quy tắc có công thức đúng vẫn có thể cho kết quả sai nếu lấy nhầm dữ liệu. Functional phải mô tả ý nghĩa và nguồn của từng nhóm dữ liệu trước khi bàn đến tên bảng hoặc mã trường kỹ thuật.

| Nhóm dữ liệu | Ví dụ | Cần xác nhận |
|---|---|---|
| Dữ liệu tổ chức | Mã công ty, đơn vị mua hàng, nhà máy, kho | Phạm vi pháp nhân và phạm vi vận hành nào được phép kết hợp? |
| Dữ liệu chủ | Nhà cung cấp, vật tư, đơn vị tính, thông tin định giá | Bản ghi có hiệu lực, được mở rộng đúng phạm vi và đủ điều kiện sử dụng không? |
| Dữ liệu chứng từ | Dòng đơn mua, nhập kho, hóa đơn, chứng từ hủy | Dòng nào tham chiếu dòng nào, trạng thái nào được tính? |
| Dữ liệu giá trị | Đơn giá, đơn vị giá, tiền tệ, tỷ giá, thuế, khoản phụ phí | So sánh giá thuần hay tổng thanh toán, tại ngày nào? |
| Dữ liệu kiểm soát | Trạng thái phê duyệt, ngưỡng, quyền xử lý | Ai sở hữu quy tắc, áp dụng từ thời điểm nào? |
| Dữ liệu đối chiếu | Số lượng còn mở, số dư tài khoản trung gian, công nợ | Nguồn báo cáo và thời điểm chốt dữ liệu có đồng nhất không? |

### 4.1. Chỉ rõ khóa đối chiếu

“Đối chiếu theo đơn mua” có thể chưa đủ nếu một đơn có nhiều dòng vật tư. Một hóa đơn đúng tổng lượng nhưng gán sai dòng vẫn có thể làm sai lịch sử giao nhận và giá trị.

Trong tình huống đơn giản, khóa đối chiếu lượng là **số đơn mua + số dòng đơn mua**. Khi thiết kế thực tế cần theo dõi thêm đối tượng như lần giao, lô hoặc đối tượng phân bổ, phải xác nhận mức chi tiết cần kiểm soát. Không tự gộp những dòng có cùng vật tư nhưng có giá hoặc mục đích sử dụng khác nhau.

### 4.2. Chuẩn hóa đơn vị trước khi so sánh

Ví dụ, đơn mua sử dụng thùng, kho quản lý chiếc, hóa đơn sử dụng thùng. Nếu 1 thùng bằng 12 chiếc, số lượng hóa đơn 3 thùng tương đương 36 chiếc. Không thể so trực tiếp số 3 với số 36.

Đặc tả cần nêu:

- Đơn vị nào là đơn vị kiểm soát chung.
- Tỷ lệ quy đổi lấy từ dữ liệu nào và có hiệu lực khi nào.
- Có cho phép lượng lẻ không và cần bao nhiêu chữ số thập phân.
- Khi thiếu hoặc mâu thuẫn tỷ lệ quy đổi, hệ thống phản hồi thế nào.

Cũng cần phân biệt đơn giá cho một đơn vị với đơn giá cho một số lượng đơn vị. Ví dụ, giá cho 100 chiếc phải được chuyển đúng trước khi đối chiếu với giá cho một chiếc.

### 4.3. Thiếu dữ liệu phải có hành vi xác định

Không nên mô tả chung là “báo lỗi nếu thiếu thông tin”. Với mỗi trường bắt buộc, cần nêu ai bổ sung được và chứng từ có được lưu ở trạng thái chưa hoàn tất hay không.

Ví dụ: khi thiếu mã vật tư của dòng thuộc quy trình mua nhập kho, người dùng cần biết dòng nào thiếu và phải bổ sung dữ liệu gì. Việc lưu nháp, gửi xử lý hoặc từ chối hoàn toàn là các lựa chọn cần thống nhất. Functional không tự chọn một lựa chọn rồi xem đó là ý nghĩa hiển nhiên của yêu cầu.

## 5. Mô tả kết quả ở nhiều lớp

Thông báo “thành công” chỉ xác nhận một phần hành vi. Một quy trình liên phân hệ phải được kiểm tra đồng thời ở những lớp có tác động.

| Lớp kết quả | Câu hỏi kiểm chứng |
|---|---|
| Trạng thái xử lý | Chứng từ đã ghi sổ, chờ xử lý hay bị từ chối? |
| Quan hệ chứng từ | Hóa đơn tham chiếu đúng dòng đơn mua và ghi nhận được trong lịch sử liên quan không? |
| Số lượng | Lượng tồn, lượng đã nhận, đã lập hóa đơn và lượng còn mở thay đổi đúng không? |
| Giá trị | Giá trị hàng tồn và giá trị hóa đơn được tính theo căn cứ đã thống nhất không? |
| Kế toán | Bút toán Nợ/Có có đúng ý nghĩa nghiệp vụ, tổng số tiền và kỳ ghi sổ không? |
| Kiểm soát chi phí | Có phát sinh chi phí, phân bổ hoặc chênh lệch thuộc đối tượng kiểm soát nào không? |
| Truy vết | Có xác định được người thực hiện, thời điểm và nguồn chứng từ không? |

Không phải giao dịch nào cũng làm thay đổi tất cả các lớp. Chính yêu cầu phải xác định lớp nào có tác động. Ví dụ, trong tình huống mua vật tư nhập kho chưa xuất dùng, không tự suy rằng giá trị mua hàng phải xuất hiện ngay như chi phí tiêu dùng trên một trung tâm chi phí.

Với bán hàng, sản xuất hoặc logistics, cách làm tương tự: xác định sự kiện nghiệp vụ, thay đổi trạng thái, thay đổi lượng và tác động giá trị. Thời điểm giao hàng, xuất kho, ghi nhận hóa đơn và ghi nhận kế toán phải được xác định theo thiết kế quy trình, không suy từ việc người dùng vừa nhấn một nút có tên quen thuộc.

## 6. Tình huống đầy đủ: kiểm soát hóa đơn mua hàng nhập kho

### 6.1. Bối cảnh và giả định

Doanh nghiệp mua vật tư để nhập kho. Kế toán muốn ngăn việc ghi nhận công nợ cho số lượng chưa được nhận theo quy tắc đã thống nhất.

| Dữ kiện | Giá trị |
|---|---|
| Mã công ty | C100 |
| Nhà máy và kho | P100 / K01 |
| Nhà cung cấp | NCC01 |
| Vật tư | VT01 |
| Đơn vị tính cho mua, nhận và hóa đơn | Chiếc |
| Tiền tệ | VND |
| Đơn mua dùng trong bài | PO01, dòng 10 |
| Số lượng đặt | 100 chiếc |
| Đơn giá | 200.000 VND/chiếc |
| Giá trị đơn mua | 20.000.000 VND |
| Lượng đã nhập kho hợp lệ | 60 chiếc |
| Lượng hóa đơn hiện tại | 50 chiếc |

Các giả định có hiệu lực cho toàn bộ tình huống này:

1. Dữ liệu chủ và dữ liệu tổ chức đã hợp lệ; đơn mua đã đủ điều kiện thực hiện.
2. Mua hàng thuộc loại nhập kho có định giá; giá trị nhập kho bằng lượng nhận nhân đơn giá nêu trên.
3. Không có thuế, vận chuyển, chiết khấu, ngoại tệ hoặc chênh lệch giá. Đơn giá hóa đơn phải bằng đơn giá đơn mua.
4. Chưa có xuất kho, trả hàng, hủy chứng từ, hóa đơn trước đó hoặc điều chỉnh khác.
5. Nghiệp vụ nằm trong kỳ cho phép ghi sổ. Không có thay đổi giá hoặc định giá lại giữa các bước.
6. Điểm kiểm soát là yêu cầu **ghi sổ hóa đơn**. Nếu không đạt, yêu cầu ghi sổ bị từ chối và không phát sinh bút toán. Việc lưu nháp nếu có không được tính là hóa đơn đã ghi sổ.
7. Mọi lần yêu cầu ghi sổ đều phải đối chiếu lại dữ liệu hiện hành. Cơ chế thực hiện cần bảo đảm các yêu cầu đồng thời không sử dụng trùng lượng còn được phép lập hóa đơn.
8. Tên tài khoản trong bài chỉ mô tả chức năng kế toán; số hiệu tài khoản cụ thể phải được ánh xạ theo hệ thống tài khoản của doanh nghiệp.

Đây là hành vi mục tiêu đã giả định cho bài học. Không được suy rằng mọi hệ thống SAP đều có sẵn đúng cách từ chối trước ghi sổ này. Functional cần đánh giá khả năng chuẩn, cấu hình hiện có và nhu cầu bổ sung trước khi cam kết phương án triển khai.

### 6.2. Bộ quy tắc nghiệp vụ

| Mã | Quy tắc | Nếu không đạt |
|---|---|---|
| R01 | Hóa đơn thuộc NCC01, C100 và tham chiếu đúng PO01/dòng 10 trong tình huống | Từ chối ghi sổ và chỉ rõ tham chiếu hoặc đối tác không phù hợp |
| R02 | Số lượng hóa đơn phải lớn hơn 0 và không vượt lượng nhận còn chưa lập hóa đơn | Từ chối ghi sổ, hiển thị lượng còn được phép |
| R03 | Đơn giá hóa đơn phải bằng 200.000 VND/chiếc và dùng VND | Từ chối ghi sổ, hiển thị giá hoặc tiền tệ không phù hợp |
| R04 | Chỉ khi các kiểm tra đều đạt mới ghi sổ và cập nhật lịch sử liên quan | Không tạo bút toán và không tăng lượng hóa đơn đã ghi sổ khi kiểm tra thất bại |
| R05 | Sau ghi sổ, lượng và giá trị trên chứng từ nghiệp vụ phải đối chiếu được với kế toán | Ghi nhận sai lệch để điều tra; không xem có số chứng từ là đủ bằng chứng hoàn tất |

R01 trong bảng sử dụng các mã cụ thể để kiểm thử bộ dữ liệu này. Quy tắc đưa vào vận hành phải kiểm tra quan hệ hợp lệ giữa nhà cung cấp, mã công ty và đơn mua đang được tham chiếu, không cố định tất cả giao dịch vào NCC01 hoặc PO01.

### 6.3. Tính kết quả trước khi thực hiện trên hệ thống

Trước hóa đơn:

```text
Lượng nhận ròng = 60 chiếc
Lượng hóa đơn đã ghi sổ = 0 chiếc
Lượng còn được lập hóa đơn = 60 - 0 = 60 chiếc

Lượng hóa đơn hiện tại = 50 chiếc
0 < 50 <= 60: đạt R02

Đơn giá hóa đơn = đơn giá đơn mua = 200.000 VND/chiếc: đạt R03
Giá trị hóa đơn = 50 × 200.000 = 10.000.000 VND
```

Sau ghi sổ thành công:

```text
Lượng còn chưa nhận = 100 - 60 = 40 chiếc
Lượng đã nhận nhưng chưa lập hóa đơn = 60 - 50 = 10 chiếc
Giá trị lượng chưa nhận = 40 × 200.000 = 8.000.000 VND
Giá trị đã nhận chưa lập hóa đơn = 10 × 200.000 = 2.000.000 VND
```

Hai số 40 và 10 thể hiện hai quan hệ khác nhau. Lượng chưa nhận dùng để theo dõi phần giao hàng còn lại. Lượng đã nhận chưa lập hóa đơn dùng để đối chiếu phần nhận hàng chưa có hóa đơn tương ứng. Không dùng thay nhau và không cộng gộp rồi gọi chung là “lượng còn mở” mà không giải thích.

### 6.4. Kết quả chứng từ và kế toán mong đợi

Theo giả định định giá của bài, bước nhập kho tạo tác động:

| Tài khoản theo chức năng | Nợ | Có |
|---|---:|---:|
| Hàng tồn kho | 12.000.000 | — |
| Trung gian nhận hàng/nhận hóa đơn, gọi tắt GR/IR | — | 12.000.000 |

Bước ghi sổ hóa đơn 50 chiếc tạo tác động:

| Tài khoản theo chức năng | Nợ | Có |
|---|---:|---:|
| GR/IR | 10.000.000 | — |
| Công nợ phải trả NCC01 | — | 10.000.000 |

Đơn mua trong tình huống này chưa làm phát sinh bút toán sổ cái thực tế tại thời điểm tạo đơn. Việc theo dõi cam kết nếu có thuộc thiết kế khác và không được dùng thay cho bút toán thực tế trên.

Kết quả sau cả hai bước:

| Đại lượng | Kết quả mong đợi |
|---|---:|
| Tồn kho VT01 do các nghiệp vụ trong bài tạo ra | 60 chiếc |
| Giá trị tồn kho tương ứng | 12.000.000 VND |
| Công nợ phải trả NCC01 từ hóa đơn | Có 10.000.000 VND |
| Số dư GR/IR từ chuỗi nghiệp vụ | Có 2.000.000 VND |
| Lượng đã nhận chưa lập hóa đơn | 10 chiếc |

Số dư Có 2.000.000 VND trên GR/IR phù hợp với 10 chiếc đã nhận chưa có hóa đơn theo đơn giá 200.000 VND. Trong bối cảnh này, số dư đó có lời giải thích nghiệp vụ; không phải cứ tài khoản trung gian chưa bằng không là lỗi cấu hình.

Bằng chứng cần thu thập gồm tham chiếu đơn mua/dòng mua, chứng từ nhận hàng, hóa đơn đã ghi sổ, chứng từ kế toán liên quan và dữ liệu đối chiếu tại cùng thời điểm. Dùng số dư hoặc phát sinh giới hạn theo phạm vi tình huống; số dư toàn tài khoản có thể chứa nhiều giao dịch khác.

### 6.5. Thử một lần ghi sổ không đạt

Sau hóa đơn 50 chiếc đã ghi sổ, lượng còn được phép là 10 chiếc. Nếu người dùng yêu cầu ghi sổ thêm 11 chiếc:

```text
Lượng nhận ròng = 60
Lượng hóa đơn đã ghi sổ = 50
Lượng còn được lập = 10

11 > 10: không đạt R02
```

Kết quả mong đợi:

- Hệ thống từ chối yêu cầu ghi sổ và chỉ rõ lượng còn được phép là 10 chiếc ở dòng tham chiếu tương ứng.
- Không phát sinh thêm công nợ hoặc bút toán GR/IR từ yêu cầu bị từ chối.
- Lượng hóa đơn đã ghi sổ vẫn là 50 chiếc; lượng còn được lập vẫn là 10 chiếc.
- Nếu có bản nháp, trạng thái phải thể hiện rõ chưa ghi sổ và không được đưa vào số liệu như một hóa đơn đã ghi sổ.

Không chấp nhận một kết quả chỉ hiện thông báo cảnh báo nhưng vẫn ghi sổ, vì nó trái hành vi mục tiêu của R02 và R04 trong tình huống này.

## 7. Chuyển quy tắc thành tiêu chí chấp nhận

Tiêu chí chấp nhận phải giúp hai người kiểm thử độc lập đưa ra cùng kết luận từ cùng dữ liệu. Có thể dùng cấu trúc **Cho trước – Khi – Thì**.

**AC01 — Hóa đơn hợp lệ:** Cho trước PO01/dòng 10 đã nhận 60 chiếc, chưa có hóa đơn; khi ghi sổ 50 chiếc với đơn giá 200.000 VND; thì hóa đơn được ghi sổ, công nợ tăng Có 10.000.000 VND, GR/IR phát sinh Nợ 10.000.000 VND và lượng nhận chưa lập hóa đơn còn 10 chiếc.

**AC02 — Vượt lượng còn lại:** Cho trước tình trạng sau AC01; khi yêu cầu ghi sổ thêm 11 chiếc cùng giá; thì ghi sổ bị từ chối, không có phát sinh kế toán mới và lượng còn được phép vẫn là 10 chiếc.

**AC03 — Đúng điểm giới hạn:** Cho trước một bộ dữ liệu độc lập có 10 chiếc còn được phép; khi yêu cầu ghi sổ đúng 10 chiếc với các điều kiện khác hợp lệ; thì kiểm tra lượng được chấp nhận. Trường hợp này chứng minh dấu so sánh là “nhỏ hơn hoặc bằng”.

**AC04 — Không sử dụng trùng lượng:** Cho trước một bộ dữ liệu độc lập có 10 chiếc còn được phép; khi hai yêu cầu ghi sổ 10 chiếc cùng xử lý trên một dòng; thì tổng lượng ghi sổ thêm không được vượt 10 chiếc. Yêu cầu không thể hoàn tất phải nhận được phản hồi phù hợp sau khi dữ liệu được kiểm tra lại.

AC04 mô tả kết quả nghiệp vụ cần bảo đảm. Cơ chế khóa, kiểm tra lại hoặc phối hợp xử lý cụ thể cần được thiết kế và kiểm thử cùng người phụ trách kỹ thuật nếu có.

### 7.1. Ma trận kiểm thử ngắn

Các ca dưới đây độc lập, trừ ca được ghi rõ dùng trạng thái sau AC01. Mỗi ca phải khôi phục dữ liệu hoặc dùng chứng từ riêng để không cộng dồn ngoài ý muốn.

| Ca | Trạng thái đầu vào | Hành động | Kết quả chính |
|---|---|---|---|
| T01 | Nhận 60, chưa có hóa đơn | Ghi sổ 50, giá đúng | Thành công; giá trị 10.000.000 VND |
| T02 | Nhận 60, chưa có hóa đơn | Ghi sổ 61, giá đúng | Từ chối; không phát sinh bút toán |
| T03 | Sau AC01, còn 10 | Ghi sổ thêm 11 | Từ chối; vẫn còn 10 |
| T04 | Còn 10 trên bộ dữ liệu riêng | Ghi sổ đúng 10 | Đạt kiểm tra lượng |
| T05 | Nhận 60, chưa có hóa đơn | Ghi sổ 50, giá 201.000 VND | Từ chối vì R03 |
| T06 | Nhận 60, chưa có hóa đơn | Ghi sổ lượng 0 | Từ chối vì R02 |
| T07 | Chưa nhận hàng | Ghi sổ 1 chiếc | Từ chối vì lượng còn được phép bằng 0 |
| T08 | Còn 10 trên bộ dữ liệu riêng | Hai yêu cầu đồng thời, mỗi yêu cầu 10 | Tổng ghi sổ thêm không vượt 10 |

Nếu triển khai bao gồm trả hàng, hủy chứng từ hoặc quy đổi đơn vị, phải bổ sung dữ liệu và ca kiểm thử cho các nhánh đó. Không đánh dấu chúng đã được kiểm chứng chỉ vì đường đi chính của bài đã chạy thành công.

## 8. Giữ quan hệ truy vết từ yêu cầu đến bằng chứng

Một mã yêu cầu giúp kết nối trao đổi nghiệp vụ, quyết định thiết kế và kết quả kiểm thử.

| Yêu cầu | Quy tắc | Dữ liệu trọng yếu | Tiêu chí/ca kiểm thử | Bằng chứng |
|---|---|---|---|---|
| BR01: Không ghi công nợ vượt lượng nhận chưa lập hóa đơn | R02, R04 | Lượng nhận ròng, lượng đã lập ròng, dòng đơn mua | AC01–AC04; T01–T04, T06–T08 | Lịch sử chứng từ, phản hồi kiểm tra và phát sinh kế toán |
| BR02: Không chấp nhận sai giá trong phạm vi bài | R03 | Giá đơn mua, giá hóa đơn, đơn vị giá, tiền tệ | T05 và ca giá khớp | Dòng giá tham chiếu và kết quả ghi sổ |
| BR03: Giải thích được số dư trung gian | R05 | Giá trị nhận, giá trị hóa đơn, tham chiếu kế toán | Đối chiếu sau T01 | GR/IR Có 2.000.000 VND tương ứng 10 chiếc |

Khi một yêu cầu thay đổi, lần theo các quan hệ này để xác định dữ liệu, thiết kế và ca kiểm thử bị ảnh hưởng.

Ví dụ, nếu nghiệp vụ muốn cho phép sai giá trong một ngưỡng, cần thay R03, xác định cách tính chênh lệch, cách ghi nhận giá trị chênh lệch, thẩm quyền ngoại lệ và các ca ở điểm giới hạn. Không chỉ sửa thông báo lỗi rồi coi yêu cầu đã hoàn tất.

## 9. Phân định trách nhiệm và quyết định còn mở

Functional chịu trách nhiệm làm rõ và liên kết các phần, nhưng không tự quyết mọi chính sách kinh doanh.

- **Chủ quy trình nghiệp vụ** xác nhận mục tiêu, phạm vi kiểm soát và trường hợp ngoại lệ được phép.
- **Người phụ trách dữ liệu** xác nhận nguồn, ý nghĩa, chất lượng và quyền thay đổi dữ liệu chủ.
- **Đại diện tài chính và kiểm soát chi phí** xác nhận ý nghĩa bút toán, tài khoản theo chức năng, kỳ và đối tượng chi phí có liên quan.
- **Người phụ trách cấu hình, tích hợp hoặc phát triển** cùng functional đánh giá cách thực hiện và hạn chế kỹ thuật.
- **Người kiểm thử và đại diện người dùng** xác nhận hành vi bằng dữ liệu, chứng từ và tiêu chí đã thống nhất.

Một sổ quyết định ngắn có thể ghi: vấn đề, các lựa chọn, người quyết định, ngày cần chốt, quyết định cuối cùng và phần bị ảnh hưởng. Không ghi “sẽ theo chuẩn SAP” nếu chưa xác định chuẩn nào, có phù hợp thiết kế đang dùng không và đã đáp ứng yêu cầu cụ thể chưa.

Đầu vào chưa rõ có thể tiếp tục được khảo sát; tuy nhiên, những nhánh chưa chốt không được trình bày như cấu hình đã sẵn sàng hoặc tiêu chí đã được nghiệm thu.

## 10. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Chép nguyên câu người dùng thành đặc tả | Mỗi người hiểu “đúng” hoặc “hợp lệ” khác nhau | Tách sự kiện, dữ liệu, điều kiện và kết quả |
| Viết ngay tên cấu hình hoặc yêu cầu phát triển | Giải pháp có thể không giải quyết mục tiêu | Chốt hành vi và kiểm tra khả năng đáp ứng trước |
| Chỉ kiểm tra màn hình hoặc số chứng từ | Bỏ sót bút toán hoặc lượng bị cập nhật sai | Đối chiếu các lớp kết quả có liên quan |
| So sánh tổng đơn mua thay vì từng dòng | Sai lệch giữa các dòng có thể bù trừ | Xác định khóa và mức chi tiết đối chiếu |
| Quên hóa đơn đã ghi sổ trước đó | Cho phép lập hóa đơn vượt lượng nhận theo cộng dồn | Tính lượng còn được phép từ dữ liệu ròng |
| Dùng số dư toàn tài khoản để kết luận một ca | Giao dịch khác làm sai kết luận | Lọc cùng phạm vi và cùng thời điểm |
| Không xác định điểm bằng của ngưỡng | Người cấu hình và người kiểm thử dùng dấu khác nhau | Ghi rõ công thức và ca ở biên |
| Cho phép ngoại lệ mà không xác định quyền | Kiểm soát bị vượt qua thiếu truy vết | Chốt người có thẩm quyền và bằng chứng quyết định |

## 11. Bài tập tự thực hành

Dùng một tình huống độc lập với PO01. Không cộng dồn số liệu của phần minh họa.

Một đơn mua có 80 chiếc vật tư, đơn giá 150.000 VND/chiếc. Kho đã nhận hợp lệ 50 chiếc. Kế toán đã ghi sổ hóa đơn cho 40 chiếc, cùng đơn giá. Dùng cùng giả định về nhập kho có định giá, không có thuế, phụ phí, ngoại tệ, xuất dùng hoặc điều chỉnh. Quy tắc chặn vượt lượng và khớp giá giống phần 6.

Thực hiện các yêu cầu sau trước khi xem phần đối chiếu:

1. Viết một quy tắc kiểm tra lượng có sự kiện kích hoạt, công thức và phản ứng khi không đạt.
2. Tính lượng chưa nhận, lượng nhận chưa lập hóa đơn và giá trị của mỗi phần.
3. Xác định giá trị tồn kho, công nợ phải trả và số dư GR/IR phát sinh từ chuỗi nghiệp vụ này.
4. Người dùng yêu cầu ghi sổ thêm 15 chiếc. Nêu kết quả mong đợi và những số liệu phải giữ nguyên.
5. Đề xuất một ca kiểm thử tại đúng điểm giới hạn.

### Tự đối chiếu

Trước yêu cầu mới:

```text
Giá trị đơn mua = 80 × 150.000 = 12.000.000 VND
Giá trị nhập kho = 50 × 150.000 = 7.500.000 VND
Giá trị hóa đơn đã ghi sổ = 40 × 150.000 = 6.000.000 VND

Lượng chưa nhận = 80 - 50 = 30 chiếc
Giá trị chưa nhận = 30 × 150.000 = 4.500.000 VND

Lượng đã nhận chưa lập hóa đơn = 50 - 40 = 10 chiếc
Giá trị đã nhận chưa lập hóa đơn = 10 × 150.000 = 1.500.000 VND
```

Tồn kho là 50 chiếc, trị giá 7.500.000 VND. Công nợ phải trả phát sinh là Có 6.000.000 VND. GR/IR có phát sinh Có 7.500.000 VND từ nhận hàng và Nợ 6.000.000 VND từ hóa đơn, còn số dư Có 1.500.000 VND.

Yêu cầu ghi sổ thêm 15 chiếc bị từ chối vì chỉ còn 10 chiếc được phép lập hóa đơn. Theo hành vi đã chọn, không tạo bút toán mới; lượng hóa đơn đã ghi sổ vẫn là 40 chiếc và số dư GR/IR vẫn Có 1.500.000 VND.

Ca tại điểm giới hạn dùng trạng thái có 10 chiếc còn được phép và yêu cầu ghi sổ đúng 10 chiếc, giá 150.000 VND/chiếc. Kết quả mong đợi là kiểm tra lượng được chấp nhận; nếu mọi điều kiện khác đạt, hóa đơn thêm 1.500.000 VND được ghi sổ, công nợ từ toàn bộ chuỗi thành Có 7.500.000 VND và GR/IR của chuỗi về không.

## 12. Dấu hiệu một yêu cầu đã đủ rõ để chuyển sang thiết kế

Bạn có thể giải thích bằng dữ liệu cụ thể: sự kiện nào kích hoạt xử lý, điều kiện nào được kiểm tra, vì sao một giao dịch được chấp nhận hoặc bị từ chối, và những chứng từ cùng bút toán nào phải xuất hiện sau đó.

Bạn cũng có thể đưa cho người khác một bộ dữ liệu đầu vào và tiêu chí chấp nhận để họ kiểm thử mà không cần đoán ý. Khi yêu cầu đi qua nhiều phân hệ, số lượng và giá trị phải nối được từ dữ liệu chủ, chứng từ nghiệp vụ đến kết quả kế toán hoặc kiểm soát chi phí có liên quan. Đó là cơ sở để functional cấu hình, trao đổi thiết kế và xác định nguyên nhân sai lệch một cách có kiểm chứng.