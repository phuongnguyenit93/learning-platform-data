# Ghi nhận giả định, phạm vi loại trừ và tiêu chí nghiệm thu có thể kiểm chứng

## Mục tiêu học tập

Một yêu cầu SAP như “nhập hàng và hạch toán đúng” chưa cho biết điều kiện nào phải có trước, loại giao dịch nào được bao phủ và bằng chứng nào đủ để kết luận đạt. Nếu những điểm này chỉ được hiểu ngầm, nhóm mua hàng, kho, kế toán và người kiểm thử có thể cùng nói “đã xong” nhưng đang nói về những kết quả khác nhau.

Người làm SAP Functional cần biến các điều chưa chắc chắn thành giả định có người xác nhận, biến ranh giới công việc thành phạm vi rõ ràng và biến mong đợi thành tiêu chí có thể kiểm chứng bằng dữ liệu, chứng từ, trạng thái và bút toán. Bài học áp dụng cho các quy trình tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics.

Sau bài học, bạn có thể:

- Phân biệt giả định với sự thật đã xác minh, điều kiện tiên quyết, ràng buộc và quyết định thiết kế.
- Viết phạm vi bao gồm, phạm vi loại trừ và điểm bàn giao mà không bỏ sót phụ thuộc liên phân hệ.
- Viết tiêu chí nghiệm thu có dữ kiện, kết quả mong đợi và bằng chứng rõ ràng.
- Liên kết yêu cầu, tiêu chí, kịch bản kiểm thử, kết quả thực tế và quyết định nghiệm thu.
- Xử lý khi giả định sai, dữ kiện thay đổi hoặc kết quả chưa đủ bằng chứng.

Các mã tổ chức, mã yêu cầu và số liệu trong bài đều là dữ liệu học tập. Tên ứng dụng, chứng từ và cách truy cập phụ thuộc phiên bản, hình thức triển khai và cấu hình SAP thực tế.

## 1. Phân biệt những loại thông tin thường bị trộn lẫn

| Loại thông tin | Ý nghĩa | Ví dụ | Cách quản lý |
|---|---|---|---|
| Sự thật đã xác minh | Thông tin có bằng chứng phù hợp tại thời điểm xác minh | Vật tư mẫu đã có dữ liệu định giá tại plant dùng để thử | Ghi nguồn, phạm vi và thời điểm kiểm tra |
| Giả định | Điều tạm coi là đúng để tiếp tục phân tích nhưng chưa đủ bằng chứng | Mọi đơn vị nhận hàng trong phạm vi đều dùng cùng đơn vị cơ sở | Ghi người xác nhận, hạn xác nhận và tác động nếu sai |
| Điều kiện tiên quyết | Điều phải sẵn sàng trước khi thực hiện một bước hoặc phép kiểm | Kỳ ghi sổ cần dùng đang mở; tồn đầu phù hợp dữ kiện kiểm thử | Kiểm tra trước khi chạy, không coi thiếu điều kiện là lỗi chức năng ngay |
| Ràng buộc | Giới hạn hoặc điều bắt buộc phải tuân theo trong thiết kế | Chỉ dùng các giao diện và cơ chế mở rộng được phép trong hệ thống đích | Dùng để đánh giá và loại phương án không phù hợp |
| Quyết định | Phương án hoặc quy tắc đã được người có trách nhiệm thống nhất | Dùng giá trị thuần của cả đơn mua để xét ngưỡng phê duyệt | Ghi lý do, phạm vi áp dụng, người quyết định và phiên bản |
| Tiêu chí nghiệm thu | Điều kiện cụ thể dùng để đánh giá yêu cầu đã được đáp ứng | Sau nhận đủ 20 cái, lượng và giá trị tồn tăng đúng dữ kiện, có chứng từ tham chiếu phù hợp | Liên kết với phép kiểm và bằng chứng |

Một thông tin có thể thay đổi trạng thái theo thời gian. “Đơn vị tiền tệ dùng trong gói thử là VND” có thể ban đầu là giả định. Sau khi phạm vi được thống nhất và dữ liệu được chuẩn bị, nó trở thành quyết định phạm vi và điều kiện của kịch bản. Cần cập nhật hồ sơ thay vì giữ nhãn “giả định” mãi mãi.

Không được biến điều chưa biết thành sự thật chỉ bằng cách viết câu khẳng định. “Hệ thống tự động xác định đúng tài khoản” là một hành vi cần thiết kế và kiểm chứng, không phải giả định hợp lệ để bỏ qua việc đối chiếu tài khoản.

## 2. Ghi nhận giả định để có thể xác nhận hoặc bác bỏ

### 2.1. Một giả định tốt phải chỉ rõ tác động

Giả định không chỉ là danh sách “tạm cho rằng”. Nó cần trả lời:

1. Điều gì đang được coi là đúng?
2. Vì sao cần giả định đó, và còn thiếu bằng chứng nào?
3. Giả định áp dụng cho đối tượng, tổ chức và thời điểm nào?
4. Ai có thể xác nhận, dựa trên bằng chứng gì, trước mốc nào?
5. Nếu sai, phần thiết kế, dữ liệu hoặc tiêu chí nào phải xem lại?

Ví dụ chưa tốt:

> Dữ liệu chủ đã đầy đủ.

Ví dụ rõ hơn:

> Để chuẩn bị kịch bản nhận hàng tồn kho tại plant HN01, tạm giả định vật tư mẫu đã có dữ liệu định giá phù hợp và nhà cung cấp đã có dữ liệu phục vụ ghi nhận công nợ trong company code VN01. Chủ dữ liệu vật tư và kế toán phải xác nhận bằng kiểm tra trên môi trường thử trước khi thực hiện. Nếu thiếu, kịch bản chưa đủ điều kiện chạy; không thay đổi kết quả mong đợi để bỏ qua bước hạch toán.

Câu thứ hai tách được phạm vi, trách nhiệm và ảnh hưởng khi giả định sai. Nó không kết luận rằng thiếu dữ liệu chủ đồng nghĩa SAP thiếu chức năng.

### 2.2. Mẫu sổ theo dõi giả định

Các dòng sau minh họa cách ghi, chưa phải dữ kiện được xác nhận của một dự án thực:

| Mã | Nội dung cần xác nhận | Người phụ trách | Mốc cần xác nhận | Bằng chứng cần có | Tác động nếu sai |
|---|---|---|---|---|---|
| A-01 | Đơn vị mua, nhận và hóa đơn của vật tư mẫu cùng là cái | Chủ dữ liệu vật tư, mua hàng | Trước khi chốt dữ liệu thử | Dữ liệu vật tư và chứng từ mẫu | Cần bổ sung quy đổi, sửa số lượng kỳ vọng và phép đối chiếu |
| A-02 | Lần thử có thể thực hiện trong cùng kỳ ghi sổ đã chọn | Kế toán | Trước khi đặt lịch chạy | Xác nhận tình trạng kỳ và ngày dự kiến | Có thể cần đổi lịch hoặc thiết kế thêm ca qua kỳ |
| A-03 | Người dùng kho có quyền thực hiện bước nhận hàng và xem kết quả cần đối chiếu | Chủ vai trò, kho | Trước khi bắt đầu kiểm thử | Kiểm tra bằng tài khoản có vai trò đại diện | Chưa thể chạy đúng vai trò; cần xử lý điều kiện môi trường |
| A-04 | Gói nghiệm thu này chỉ bao phủ mua tồn kho từ bên ngoài trong nước | Chủ quy trình mua, kế toán | Trước khi chốt phạm vi | Phạm vi được thống nhất và danh sách biến thể | Nếu mở rộng sang dịch vụ hoặc giao dịch nội bộ, phải phân tích và bổ sung tiêu chí |

Trong hồ sơ thực tế nên thêm trạng thái như “chờ xác nhận”, “đã xác nhận”, “bị bác bỏ” hoặc “đã thay bằng quyết định”. Đây là nhãn quản lý minh họa, không mặc định là các trạng thái chuẩn của một công cụ SAP.

### 2.3. Không để giả định thay cho kiểm soát cần thiết

Ba cách dùng giả định sai thường gặp:

- “Người dùng luôn nhập đúng” để bỏ qua kiểm tra đầu vào mà yêu cầu cần có.
- “Dịch vụ bên ngoài luôn phản hồi” để không thiết kế trạng thái chờ và xử lý lỗi tích hợp.
- “Mọi đơn đều xử lý một lần” dù nghiệp vụ thực tế có nhận hàng, giao hàng hoặc hóa đơn từng phần.

Nếu một điều kiện có thể sai trong vận hành thông thường và gây sai lượng, tiền hoặc trách nhiệm, nhóm functional phải xác định cách xử lý. Có thể giới hạn một gói kiểm thử ban đầu, nhưng không được dùng giới hạn đó để tuyên bố toàn bộ quy trình đã được bao phủ.

## 3. Viết phạm vi bằng ranh giới nghiệp vụ

### 3.1. Phạm vi bao gồm cần đủ chiều

Một phạm vi chỉ ghi “MM và FI” chưa thể hiện công việc cụ thể. Nên mô tả ít nhất:

| Chiều phạm vi | Nội dung cần ghi |
|---|---|
| Điểm bắt đầu và kết thúc | Bắt đầu từ nhu cầu, đơn đã duyệt hay hàng thực nhận; kết thúc ở hóa đơn, công nợ hay đối chiếu thanh toán |
| Tổ chức | Company code, plant, kho, phạm vi mua/bán hoặc đơn vị liên quan |
| Đối tượng | Loại vật tư, đối tác, đối tượng chịu phí, loại đơn hoặc nhóm giao dịch |
| Biến thể | Đầy đủ hay từng phần, có trả hàng hoặc đảo, nội địa hay ngoại tệ |
| Dữ liệu và giá trị | Đơn vị tính, tiền tệ, thuế, điều kiện giá, định giá và ngày chốt |
| Vai trò | Ai tạo, thực hiện, kiểm tra, phê duyệt và tiếp nhận đầu ra |
| Tích hợp và báo cáo | Điểm bàn giao nào phải hoạt động; báo cáo và đối chiếu nào cần có |

Khi mô tả phạm vi theo đầu cuối, có thể có bước do nhóm khác triển khai nhưng vẫn là phụ thuộc cần xác nhận. Việc một nhóm không sở hữu cấu hình FI không làm tác động kế toán của nhập kho biến mất khỏi tiêu chí kiểm chứng.

### 3.2. Phạm vi loại trừ phải rõ và có lý do

Một dòng loại trừ tốt cần ghi:

- Nội dung cụ thể chưa được cung cấp hoặc chưa được nghiệm thu trong gói này.
- Lý do và ranh giới, chẳng hạn thuộc gói khác hoặc chưa nằm trong đợt triển khai.
- Đầu vào hoặc đầu ra vẫn phải bàn giao cho phần bị loại trừ.
- Nhóm tiếp nhận và ảnh hưởng tới kết luận nghiệm thu.

Ví dụ:

> Gói này kết thúc khi hóa đơn mua đã ghi nhận công nợ và dữ liệu cần cho xử lý tiếp đã sẵn sàng. Chạy thanh toán và đối chiếu sao kê ngân hàng thuộc gói khác. Kế toán phải trả tiếp nhận khoản công nợ cùng đối tác, hạn thanh toán, trạng thái và tham chiếu chứng từ cần thiết. Kết quả gói này không xác nhận nhà cung cấp đã được thanh toán.

Cách ghi này giúp tránh việc “hóa đơn đã hạch toán” bị hiểu thành “quy trình mua đến trả tiền đã hoàn tất”.

### 3.3. Những loại trừ dễ gây hiểu nhầm

**“Không bao gồm FI” khi vẫn có nghiệp vụ định giá.** Có thể không thay đổi cấu hình FI trong gói công việc, nhưng vẫn phải kiểm chứng đầu ra kế toán liên quan hoặc có bằng chứng từ nhóm chịu trách nhiệm. Hãy tách phạm vi thực hiện với phạm vi ảnh hưởng và phạm vi cần kiểm tra.

**“Không bao gồm lỗi dữ liệu”.** Cần chỉ rõ ai chuẩn bị dữ liệu, ai phát hiện và sửa lỗi, và lỗi dữ liệu có làm chặn nghiệm thu không. Một câu loại trừ chung không giúp kịch bản thực thi được.

**“Không bao gồm ngoại lệ”.** Cần nêu ngoại lệ nào, tác động của việc chưa thử và phạm vi kết luận còn lại. Nếu nghiệp vụ thường xuyên có nhận từng phần mà không kiểm tra, không nên kết luận quy trình sản xuất hoặc mua hàng nói chung đã đáp ứng đầy đủ.

**Loại trừ nghĩa vụ nghiệp vụ bắt buộc bằng câu trong tài liệu.** Mô hình học tập có thể đơn giản hóa thuế hoặc ngoại tệ để minh họa. Trong dự án thực tế, không được coi việc đơn giản hóa đó là căn cứ bỏ qua những yêu cầu bắt buộc đã được xác nhận.

## 4. Viết tiêu chí nghiệm thu có thể kiểm chứng

### 4.1. Mỗi tiêu chí cần đủ thành phần

Một tiêu chí rõ thường có:

1. **Định danh:** mã liên kết được với yêu cầu.
2. **Điều kiện và dữ kiện:** trạng thái ban đầu, tổ chức, đối tượng, đơn vị, tiền tệ và ngày.
3. **Sự kiện hoặc hành động:** thao tác hay giao tiếp nào kích hoạt kết quả.
4. **Kết quả quan sát được:** lượng, giá trị, trạng thái, tài khoản, quan hệ chứng từ hoặc hành vi cho phép/chặn.
5. **Quy tắc đánh giá:** so sánh với giá trị nào, có dung sai hay thời hạn không.
6. **Bằng chứng:** xem ở đâu và cần lưu thông tin gì để người khác kiểm tra.

Có thể dùng cấu trúc:

```text
AC-xx — Tên tiêu chí
Với: điều kiện và dữ kiện đã xác định.
Khi: sự kiện hoặc hành động xảy ra.
Thì: kết quả quan sát được phải thỏa quy tắc.
Bằng chứng: định danh chứng từ, trạng thái, dữ liệu hoặc báo cáo cần lưu.
```

Cách viết “Với — Khi — Thì” giúp tổ chức câu, nhưng không tự làm tiêu chí đủ rõ. “Với dữ liệu hợp lệ, khi xử lý, thì hệ thống hoạt động đúng” vẫn thiếu dữ kiện, kết quả và bằng chứng.

### 4.2. Chuyển các câu mơ hồ thành tiêu chí cụ thể

| Câu chưa đủ rõ | Cách viết có thể kiểm chứng |
|---|---|
| Hệ thống nhập kho đúng | Với vật tư, plant, kho và số lượng của ca thử đã nêu, ghi nhận nhận hàng tạo đúng biến động lượng và chứng từ tham chiếu; nếu có định giá, giá trị và bút toán liên quan phải khớp dữ kiện |
| Hóa đơn được kiểm soát tốt | Chỉ rõ điều kiện so sánh, mức chênh lệch, điểm kiểm soát và hành vi là cảnh báo, từ chối hay chặn thanh toán |
| Báo cáo chính xác | Chốt bộ lọc, thời điểm, tiền tệ và tập chứng từ; kết quả phải đối chiếu được với nguồn và quy tắc tổng hợp |
| Quy trình nhanh | Chốt thao tác, khối lượng, điều kiện môi trường, cách đo và ngưỡng thời gian đã thống nhất |
| Người dùng sử dụng được | Chỉ rõ vai trò đại diện thực hiện được tác vụ nào với quyền tương ứng và đầu ra mong đợi |

Không tự đặt ngưỡng như “dưới ba giây” chỉ để câu có số. Ngưỡng cần phản ánh nhu cầu và điều kiện đo đã thống nhất. Nếu chưa có, ghi đây là điểm chưa chốt và xác định người có trách nhiệm quyết định.

### 4.3. Tiêu chí nghiệm thu khác kịch bản kiểm thử

Tiêu chí mô tả điều kiện cần đạt. Kịch bản kiểm thử mô tả cách tạo tình huống và thu bằng chứng để đánh giá điều kiện đó. Một tiêu chí có thể cần nhiều kịch bản; một kịch bản đầu cuối có thể cung cấp bằng chứng cho nhiều tiêu chí.

Ví dụ, tiêu chí “đơn từ ngưỡng trở lên cần phê duyệt” cần các ca dưới, bằng và trên ngưỡng, cùng các trạng thái trước và sau phê duyệt. Viết một bước “tạo đơn lớn” không đủ kiểm tra ranh giới của quy tắc.

Tiêu chí cũng không đồng nghĩa nhiệm vụ triển khai. “Đã hoàn tất cấu hình” là thông tin về công việc; “đầu vào X dẫn đến kết quả Y có bằng chứng Z” mới đánh giá được hành vi của giải pháp.

## 5. Ví dụ đầy đủ: nhận hàng và ghi nhận hóa đơn mua tồn kho

### 5.1. Phạm vi và dữ kiện học tập

Gói minh họa bắt đầu từ một đơn mua đã được phê duyệt và sẵn sàng nhận hàng, kết thúc khi nhận đủ hàng và ghi nhận đủ hóa đơn mua cùng công nợ. Không bao gồm thực hiện thanh toán.

| Thành phần | Dữ kiện |
|---|---|
| Company code giả lập | VN01 |
| Plant giả lập | HN01 |
| Kho giả lập | 0001 |
| Loại nghiệp vụ | Mua vật tư tồn kho có định giá từ nhà cung cấp bên ngoài |
| Số lượng | 20 cái |
| Đơn giá mua và giá trị tồn cho ca thử | 150.000 VND/cái |
| Tổng giá trị | 3.000.000 VND |
| Trình tự | Nhận đủ hàng trước, ghi nhận một hóa đơn đủ sau |
| Đơn vị tính | Cái trên các chứng từ, không quy đổi |
| Tồn và công nợ ban đầu của ca thử | Không có số dư hoặc giao dịch khác ảnh hưởng tập đối chiếu |
| Tiền tệ và thời điểm | VND; cùng kỳ và cùng ngày chốt được chọn cho ca thử |

Để tập trung vào quan hệ giữa lượng, giá trị và chứng từ, ca học tập không xét thuế, phụ phí, chiết khấu, chênh lệch giá, tỷ giá, trả hàng, đảo hoặc xuất dùng. Đây là giới hạn của ca minh họa; không suy ra các biến thể này không cần xử lý trong triển khai thực tế.

Điều kiện tiên quyết gồm dữ liệu chủ phù hợp, đơn mua đã duyệt, kỳ ghi sổ cần dùng sẵn sàng và người chạy có đúng vai trò đại diện. Ngày thực hiện, mã vật tư, mã nhà cung cấp và tài khoản cụ thể phải được ghi trong dữ liệu thử của hệ thống đích; không được để người chạy tự đoán.

### 5.2. Phạm vi loại trừ và điểm bàn giao

| Mã | Nội dung ngoài gói minh họa | Điểm bàn giao hoặc giới hạn kết luận |
|---|---|---|
| EX-01 | Tạo nhu cầu và phê duyệt đơn mua | Nhận đầu vào là đơn mua đã duyệt với số lượng, giá và tổ chức đúng dữ kiện |
| EX-02 | Chạy thanh toán, gửi ngân hàng, đối chiếu sao kê | Bàn giao khoản phải trả đã ghi nhận cùng thông tin cần cho nhóm kế toán phải trả; chưa kết luận đã trả tiền |
| EX-03 | Dịch vụ, tài sản, mua tiêu dùng trực tiếp và giao dịch liên công ty | Chưa có bằng chứng nghiệm thu cho các mô hình hạch toán và đối tượng khác |
| EX-04 | Nhận hoặc hóa đơn từng phần, thuế, ngoại tệ, trả hàng và đảo | Các biến thể cần ca riêng trước khi khẳng định bao phủ phạm vi vận hành tương ứng |

Phần nhận hàng và hóa đơn có tác động FI nằm trong đối chiếu của gói này. Dù cấu hình tài khoản do nhóm khác phụ trách, kết quả bút toán liên quan vẫn phải được kiểm chứng.

### 5.3. Yêu cầu và các tiêu chí

**REQ-PUR-01:** Với đơn mua và dữ kiện đã xác định, ghi nhận nhận đủ vật tư vào đúng phạm vi tồn kho, sau đó ghi nhận hóa đơn đúng nhà cung cấp, số lượng và giá trị, bảo toàn quan hệ chứng từ và tác động kế toán.

**AC-01 — Nhận hàng đúng lượng và phạm vi.**

Với tồn ban đầu bằng không của vật tư thử tại HN01/0001 và đơn mua 20 cái, khi ghi nhận nhận đủ hàng theo đơn mua, lượng tồn thuộc loại tồn đã chọn trong thiết kế phải tăng 20 cái tại đúng plant và kho. Chứng từ nhận phải tham chiếu đúng đơn mua và dòng hàng.

Bằng chứng gồm định danh chứng từ vật tư, thông tin vật tư/plant/kho, lượng và đơn vị tính, quan hệ tham chiếu và số liệu tồn trước/sau với cùng bộ lọc.

**AC-02 — Nhận hàng đúng giá trị và bút toán.**

Với ca tồn kho có định giá, không có chênh lệch hoặc thành phần giá bổ sung, khi nhận 20 cái với giá trị kỳ vọng 3.000.000 VND, giá trị tồn tăng 3.000.000 VND. Bút toán khái niệm của ca này là Nợ tồn kho 3.000.000 và Có GR/IR 3.000.000; tài khoản cụ thể phải khớp thiết kế được xác nhận.

Bằng chứng gồm chứng từ kế toán liên quan, liên hệ với sự kiện nhận hàng, company code, ngày ghi sổ, tiền tệ, tài khoản và số tiền. Tổng Nợ bằng tổng Có chưa đủ nếu tài khoản hoặc tổ chức sai.

**AC-03 — Hóa đơn tạo đúng khoản phải trả.**

Sau khi đã nhận đủ 20 cái, khi ghi nhận hóa đơn của đúng nhà cung cấp cho 20 cái × 150.000 VND, giá trị hóa đơn của ca là 3.000.000 VND. Hóa đơn phải giữ tham chiếu phù hợp với đơn mua và nhận hàng theo thiết kế kiểm tra hóa đơn. Bút toán khái niệm là Nợ GR/IR 3.000.000, Có phải trả nhà cung cấp 3.000.000.

Bằng chứng gồm định danh hóa đơn, dòng tham chiếu, đối tác, số lượng/đơn vị, giá trị và chứng từ kế toán. Không chấp nhận một khoản phải trả cùng giá trị nhưng ghi vào nhà cung cấp khác.

**AC-04 — Kết quả sau chuỗi nhất quán.**

Sau nhận hàng và hóa đơn, trong đúng tập chứng từ của ca, không có nghiệp vụ khác:

- Tồn là **20 cái**, giá trị **3.000.000 VND**.
- GR/IR của chuỗi nhận hàng và hóa đơn này cân về giá trị.
- Phải trả nhà cung cấp còn **3.000.000 VND**, vì chưa thanh toán.
- Không xuất hiện tác động thanh toán trong ca; không dùng số phải trả bằng không làm điều kiện đạt.

Bằng chứng phải cho phép nối từ dòng đơn mua tới nhận hàng, hóa đơn và các dòng kế toán liên quan. Số dư GR/IR tổng của toàn company code không thể thay cho đối chiếu tập chứng từ của ca.

Các bút toán trên là mô hình đơn giản hóa của tình huống đã nêu. Trong hệ thống SAP, bước mua hàng thông thường, nhận hàng có định giá và hóa đơn có vai trò khác nhau; nhận hàng và hóa đơn là các điểm tích hợp liên quan GR/IR và công nợ. [SAP Learning — Understanding Purchasing (MM Integration)](https://learning.sap.com/courses/configuring-additional-settings-in-financial-accounting-in-sap-s-4hana/understanding-purchasing-mm-integration).

### 5.4. Từ tiêu chí tới bằng chứng

| Tiêu chí | Phép kiểm | Kết quả thực tế cần ghi | Bằng chứng chính |
|---|---|---|---|
| AC-01 | TC-REC-01 | Tồn trước/sau, lượng nhận, phạm vi và tham chiếu | Chứng từ vật tư, dữ liệu tồn với bộ lọc |
| AC-02 | TC-REC-01 | Giá trị tăng và từng dòng hạch toán | Chứng từ kế toán nhận hàng |
| AC-03 | TC-INV-01 | Số lượng, giá trị, nhà cung cấp và khoản phải trả | Hóa đơn và chứng từ kế toán liên quan |
| AC-04 | TC-E2E-01 | Lượng tồn, giá trị tồn, GR/IR và phải trả sau chuỗi | Quan hệ chứng từ và đối chiếu theo đúng ca |

Một kịch bản có thể được tái sử dụng để cung cấp nhiều loại bằng chứng, nhưng từng tiêu chí vẫn cần kết luận riêng. “TC-REC-01 đã chạy” không tự động chứng minh cả lượng và tài khoản đều đúng nếu người chạy chỉ lưu số chứng từ.

## 6. Thu và đánh giá bằng chứng trong SAP

### 6.1. Bằng chứng phải đủ ngữ cảnh

Một ảnh chụp màn hình chỉ có số tiền không giúp xác nhận nó thuộc đúng tổ chức, chứng từ hay thời điểm. Bằng chứng nên có hoặc tham chiếu tới:

- Mã kịch bản và tiêu chí đang đánh giá.
- Môi trường, phiên bản dữ liệu hoặc phiên bản giải pháp được thử.
- Thời điểm thực hiện, người chạy và vai trò đại diện.
- Định danh chứng từ kèm ngữ cảnh cần thiết, chẳng hạn company code và năm khi áp dụng.
- Dữ liệu đầu vào, kết quả thực tế, bộ lọc báo cáo và đơn vị đo.
- Nghiệp vụ đảo, xử lý lại hoặc điều chỉnh có liên quan.

Có thể dùng ảnh, bản xuất, log hoặc truy xuất chứng từ theo khả năng công cụ. Loại bằng chứng phải phù hợp với điều cần chứng minh. Một thông báo “lưu thành công” chứng minh đã lưu ở bước đó, chưa chứng minh tài khoản, công nợ hoặc số tồn cuối đúng.

SAP Cloud ALM cho phép chuẩn bị test case và liên kết chúng với requirement hoặc user story để theo dõi quan hệ giữa yêu cầu và kiểm thử. [SAP Help — Test Preparation](https://help.sap.com/docs/cloud-alm/applicationhelp/test-preparation). Dự án có thể dùng công cụ khác; nguyên tắc vẫn là giữ được quan hệ từ điều cần đạt tới phép kiểm và kết quả thực tế.

### 6.2. Thống nhất phạm vi trước khi so sánh số liệu

Những sai khác sau có thể làm hai báo cáo khác số mà chưa đủ căn cứ kết luận lỗi:

- Một báo cáo dùng ngày ghi sổ, báo cáo kia dùng ngày chứng từ.
- Một bên chọn một kho hoặc loại tồn, bên kia chọn toàn plant.
- Một bên hiển thị tiền tệ giao dịch, bên kia dùng tiền tệ khác.
- Có chứng từ đảo hoặc nghiệp vụ phát sinh sau lần chụp bằng chứng đầu tiên.
- Một bên tính cả giao dịch khác, bên kia chỉ xét chứng từ của ca.

Functional cần ghi bộ lọc và thời điểm chốt, sau đó đối chiếu cùng một tập dữ liệu. Không sửa giá trị kỳ vọng chỉ vì báo cáo đầu tiên người dùng mở có số khác.

### 6.3. Phân biệt đạt, không đạt và chưa thể kết luận

| Trạng thái đánh giá minh họa | Ý nghĩa | Cách xử lý |
|---|---|---|
| Đạt | Đủ điều kiện chạy, kết quả thực tế thỏa tiêu chí, có bằng chứng | Ghi kết luận và tham chiếu bằng chứng |
| Không đạt | Đã thực hiện trong điều kiện phù hợp nhưng ít nhất một kết quả không thỏa | Ghi chênh lệch, tạo vấn đề và phân tích nguyên nhân |
| Bị chặn | Thiếu điều kiện hoặc phụ thuộc khiến phép kiểm chưa thực hiện đầy đủ | Ghi điều kiện thiếu, người xử lý và lịch kiểm lại |
| Chưa kiểm tra | Chưa thực hiện phép kiểm | Không suy diễn thành đạt |
| Chưa đủ bằng chứng | Có thông tin đã chạy nhưng không đủ cơ sở đánh giá | Thu bổ sung hoặc chạy lại phần cần thiết |

Các nhãn trên mô tả nguyên tắc đánh giá, không quy định trạng thái mặc định trong một sản phẩm. Khi dùng công cụ, ánh xạ theo mô hình của dự án để không biến “bị chặn” hoặc “chưa kiểm tra” thành thành công.

## 7. Khi giả định hoặc phạm vi thay đổi

Giả sử ban đầu A-01 cho rằng đơn vị mua và đơn vị cơ sở đều là cái. Sau xác minh, đơn mua dùng thùng, với 1 thùng bằng 10 cái.

Không chỉ sửa chữ “cái” trong một tài liệu. Cần đánh giá:

1. Dữ liệu chủ và quy đổi cần có ở đâu.
2. Số lượng trên đơn, nhận hàng và hóa đơn được biểu diễn theo đơn vị nào.
3. Đơn giá đang tính trên cái hay thùng, và giá trị tổng phải là bao nhiêu.
4. Báo cáo tồn hiển thị đơn vị nào.
5. Những tiêu chí, dữ kiện và bằng chứng cũ nào không còn áp dụng.

Với giá trị kinh tế không đổi của ví dụ, 2 thùng × 1.500.000 VND/thùng tương đương 20 cái × 150.000 VND/cái = 3.000.000 VND. Tuy nhiên, cần kiểm chứng cấu hình và dữ liệu quy đổi thực tế trước khi dùng cách biểu diễn mới trong kịch bản.

Một quy trình cập nhật hồ sơ nên làm rõ:

- Phát hiện thay đổi từ đâu, ai xác nhận và lý do.
- Giả định nào bị bác bỏ hoặc quyết định nào được thay thế.
- Yêu cầu, phạm vi, tiêu chí và kịch bản nào bị ảnh hưởng.
- Phiên bản mới có hiệu lực từ khi nào.
- Kết quả kiểm thử cũ còn giá trị ở phần nào và phần nào phải chạy lại.

Không sửa tiêu chí để hợp thức hóa một kết quả sai. Nếu mong đợi nghiệp vụ thật sự thay đổi, hãy ghi nhận quyết định và phiên bản mới; nếu giải pháp chưa đáp ứng mong đợi đã chốt, giữ vấn đề là chưa đạt cho tới khi được xử lý hoặc có quyết định thay đổi phù hợp.

## 8. Nghiệm thu một gói khác với tuyên bố toàn bộ hệ thống sẵn sàng

Một gói có thể đạt các tiêu chí đã chốt mà vẫn còn những phần ngoài phạm vi chưa được thử. Kết luận cần nêu đúng mức bao phủ: quy trình, tổ chức, loại đối tượng, biến thể và phiên bản được kiểm chứng.

Ngoài kết quả từng test case, quyết định nghiệm thu thường cần xem:

- Các giả định trọng yếu đã được xác nhận hoặc xử lý rõ chưa.
- Các tiêu chí trong phạm vi có đủ bằng chứng không.
- Có lỗi hoặc phụ thuộc chưa giải quyết ảnh hưởng kết quả nghiệp vụ không.
- Điểm bàn giao cho nhóm khác có đầu ra và trách nhiệm rõ chưa.
- Có phần nào chưa thử và giới hạn đó ảnh hưởng kết luận thế nào.

Không dùng tỷ lệ “95% test case đạt” làm căn cứ duy nhất. Một ca chưa đạt liên quan ghi sai công nợ có thể quan trọng hơn nhiều ca hiển thị đã đạt. Nếu có chấp nhận tồn tại vấn đề, phải chỉ rõ vấn đề, ảnh hưởng, biện pháp xử lý tạm thời, người chịu trách nhiệm và phạm vi chấp nhận; không tự đổi test case sai thành đạt.

Nghiệm thu không tự động đồng nghĩa được phép phát hành hoặc chuyển sang môi trường vận hành. Dự án cần tuân theo trách nhiệm và điều kiện chuyển giai đoạn đã thống nhất, với nội dung có thể kiểm tra được.

## 9. Mẫu ghi nhận ngắn để dùng trong công việc

```text
Mã yêu cầu:
Kết quả nghiệp vụ:
Quy trình, điểm bắt đầu và kết thúc:
Tổ chức, đối tượng, tiền tệ, đơn vị và thời điểm:

Phạm vi bao gồm:
Phạm vi loại trừ:
Điểm bàn giao và bên tiếp nhận:

Giả định:
- Mã, nội dung, người xác nhận, mốc, bằng chứng, tác động nếu sai.
Điều kiện tiên quyết:
Ràng buộc và quyết định đã chốt:

Tiêu chí nghiệm thu:
- Mã, điều kiện, sự kiện, kết quả, quy tắc đánh giá, bằng chứng.
Kịch bản kiểm thử liên quan:
Kết quả thực tế và vấn đề:
Phiên bản, ngày cập nhật, người chịu trách nhiệm:
Kết luận và giới hạn của kết luận:
```

Không nhất thiết phải tạo nhiều tài liệu tách biệt. Có thể quản lý trong một công cụ hoặc một bộ hồ sơ liên kết. Điều cần bảo đảm là người kiểm thử tìm được dữ kiện, người nghiệp vụ hiểu kết quả, và người rà soát nối được quyết định với bằng chứng.

## 10. Bài tập tự đối chiếu

### Đề bài

Bạn nhận được ghi chú yêu cầu sau:

> Áp dụng cho mua hàng. Giả định dữ liệu đúng. Không bao gồm FI và lỗi. Nghiệm thu khi nhận hàng thành công, hóa đơn chạy ổn và báo cáo khớp. Thanh toán làm sau.

Hãy chỉ ra ít nhất sáu điểm cần làm rõ. Sau đó viết lại một tiêu chí nhận hàng có định giá với dữ kiện độc lập sau:

- Mua và nhận đủ 12 cái vật tư tồn kho, đơn giá 200.000 VND/cái.
- Không có tồn đầu hoặc giao dịch khác; cùng đơn vị tính, tiền tệ VND.
- Không có thuế, phụ phí, chênh lệch giá, xuất dùng hoặc đảo trong ca học tập.
- Đúng plant, kho và company code sẽ được ghi cụ thể trong dữ liệu thử.
- Ca này mới kiểm tra nhận hàng; chưa ghi nhận hóa đơn hoặc thanh toán.

### Tự đối chiếu

Những điểm cần làm rõ gồm:

1. “Mua hàng” bao phủ loại hàng, tổ chức và biến thể nào.
2. Quy trình bắt đầu ở đâu và kết thúc ở sự kiện nào.
3. “Dữ liệu đúng” gồm dữ liệu nào, ai chuẩn bị và bằng chứng xác nhận ra sao.
4. “Không bao gồm FI” là không thay đổi cấu hình hay không kiểm tra tác động; nếu nhận hàng có định giá thì bút toán liên quan vẫn cần đối chiếu.
5. “Không bao gồm lỗi” chưa xác định trách nhiệm xử lý dữ liệu, môi trường và sai lệch chức năng.
6. “Thành công”, “chạy ổn” và “khớp” thiếu lượng, giá trị, trạng thái, bộ lọc và nguồn đối chiếu.
7. Thanh toán ngoài phạm vi nhưng cần chỉ rõ khoản phải trả được bàn giao ở trạng thái nào và ai tiếp nhận.
8. Chưa có giả định cần xác nhận, tiêu chí đánh giá và bằng chứng theo từng yêu cầu.

Một tiêu chí nhận hàng có thể viết:

> Với đơn mua 12 cái × 200.000 VND, dữ liệu và phạm vi tổ chức đã được xác nhận, tồn ban đầu bằng không và không có giao dịch khác, khi ghi nhận nhận đủ hàng theo đúng đơn mua, lượng tồn tại đúng plant/kho tăng 12 cái và giá trị tồn tăng 2.400.000 VND. Chứng từ vật tư giữ tham chiếu đúng đơn mua/dòng hàng; chứng từ kế toán liên quan ghi Nợ tồn kho 2.400.000 và Có GR/IR 2.400.000 theo tài khoản đã chốt. Bằng chứng gồm định danh chứng từ, lượng, đơn vị, phạm vi tồn, giá trị, ngày, tiền tệ và các dòng kế toán.

Sau ca này, GR/IR còn phần ghi Có 2.400.000 VND của nhận hàng vì chưa có hóa đơn; không yêu cầu GR/IR cân về không ở thời điểm này. Chưa có hóa đơn cũng có nghĩa chưa thể dùng ca nhận hàng để kết luận công nợ hóa đơn và thanh toán đã đúng.

Việc ghi nhận giả định, loại trừ và tiêu chí tốt giúp người làm SAP Functional xác định chính xác điều gì đã biết, điều gì còn phải xác nhận và điều gì đã được chứng minh. Giá trị của hồ sơ nằm ở khả năng đi từ yêu cầu đến dữ kiện, chứng từ và kết quả có thể kiểm tra lại.