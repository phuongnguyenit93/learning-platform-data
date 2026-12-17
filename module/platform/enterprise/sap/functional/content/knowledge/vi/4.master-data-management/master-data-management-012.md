# Theo dõi Business Partner đã được phê duyệt nhưng chưa đồng bộ đủ vai trò sang đơn vị nhận

Một Business Partner đã được phê duyệt ở nơi quản trị vẫn có thể chưa sử dụng được đầy đủ tại đơn vị nhận. Dữ liệu chung có thể đã đến, phần mua hàng đã có nhưng phần kế toán chưa được tạo; hoặc dữ liệu đã đến đúng hệ thống nhưng thiếu company code, purchasing organization hay sales area cần dùng.

Thông báo “đã gửi thành công” cũng chưa chứng minh đơn vị nhận có đủ dữ liệu. Functional cần nối được **nội dung được phê duyệt, dữ liệu có hiệu lực tại nguồn, thông điệp được gửi, kết quả xử lý ở đích và hành vi giao dịch**. Nhờ đó, vấn đề được giao đúng nơi xử lý, thay vì tạo thêm BP hoặc sửa tay nhiều chỗ làm mất khả năng truy vết.

Bài học dùng tình huống một BP nhà cung cấp được phân phối từ nơi quản trị sang một hệ thống SAP S/4HANA nhận. Các mã, thông điệp và kết quả trung gian là giả định học tập, không mô tả một sự cố có thật. Cách đồng bộ và công cụ theo dõi phải được xác nhận theo sản phẩm, phiên bản cùng kiến trúc triển khai.

## 1. Xác định “đơn vị nhận” là hệ thống hay phạm vi tổ chức

Có hai tình huống cần phân biệt:

| Tình huống | Điều thực sự cần kiểm tra |
|---|---|
| Nguồn quản trị và ERP nhận là hai hệ thống/ngữ cảnh dữ liệu khác nhau | Lựa chọn dữ liệu, thông điệp, ánh xạ, khóa và xử lý nguồn–đích |
| Dữ liệu được duy trì trong cùng hệ thống, nhưng cần mở rộng sang đơn vị tổ chức khác | Nội dung đã duyệt, activation, vai trò và các phần dữ liệu tổ chức; có thể không có bước truyền giữa hệ thống |

Không tìm lỗi giao diện nếu kiến trúc thực tế chỉ thiếu phần mở rộng trong cùng hệ thống. Ngược lại, có dữ liệu active tại hub không chứng minh ERP nhận đã có dữ liệu đó.

Trong bài, “đích” là ERP-R. Phạm vi nghiệp vụ cần sử dụng là company code C200 và purchasing organization O200. Như vậy phải kiểm cả **đúng ERP-R** lẫn **đúng C200/O200**.

## 2. Vai trò BP khác vai trò của người dùng

Một BP có thể có các vai trò nghiệp vụ như nhà cung cấp hoặc khách hàng. Người dùng đăng nhập cũng có vai trò/quyền, nhưng đây là đối tượng khác.

| Khái niệm | Ví dụ | Ý nghĩa |
|---|---|---|
| BP role | Vai trò nhà cung cấp kế toán hoặc mua hàng | BP được dùng với ý nghĩa nào |
| Dữ liệu theo tổ chức của BP | C200, O200 hoặc sales area liên quan | BP có đủ dữ liệu để dùng ở phạm vi nào |
| Vai trò/quyền người dùng | Quyền xem hoặc duy trì BP, quyền giao dịch | Người đang kiểm tra được thấy/làm gì |

Không thấy một phần BP có thể do phần đó chưa tồn tại, chưa có hiệu lực, không thuộc phạm vi lọc hoặc người kiểm tra không được xem. Trước khi kết luận mất đồng bộ, cần người có quyền phù hợp đọc lại dữ liệu đích.

Trong bối cảnh S/4HANA, các mã chuẩn thường gặp gồm FLVN00 cho FI Supplier và FLVN01 cho Supplier; phía khách hàng có FLCU00/FLCU01. Phạm vi vai trò cụ thể phải đọc theo sản phẩm và dữ liệu được triển khai. [Nguồn: SAP Help — Manage Business Partner Master Data, danh sách vai trò](https://help.sap.com/docs/SAP_S4HANA_CLOUD/186460fdc35a4b64a713da9bb00deb1e/e28f3bd8baff43b7a63287cf47ea5f60.html?locale=zh-CN&state=PRODUCTION&version=2608.500).

Có tên FLVN00 trong danh sách vai trò chưa chứng minh đã đủ dữ liệu kế toán tại C200. Tương tự, FLVN01 không thay cho dữ liệu mua hàng hợp lệ tại O200.

## 3. Thiết kế một ma trận phạm vi kỳ vọng

Trước điều tra, viết chính xác đích cần nhận những phần nào. Không dùng yêu cầu “đồng bộ hết BP” nếu kiến trúc chỉ cần phân phối một số vai trò.

| Phần dữ liệu | Nguồn được duyệt | ERP-R cần có | Bằng chứng hoàn tất |
|---|---|---|---|
| Danh tính BP | BP-S125 và định danh thực thể đã xác nhận | Đúng thực thể, đúng khóa đích | Đọc lại dữ liệu chung cùng key mapping |
| FLVN01 | Vai trò nhà cung cấp mua hàng | Có hiệu lực theo thiết kế | Vai trò thực tế và dữ liệu nhà cung cấp |
| O200 | Tiền tệ đơn mua, điều kiện mua cùng trường bắt buộc | Đủ và đúng giá trị | Phần purchasing organization ở đích |
| FLVN00 | Vai trò nhà cung cấp kế toán | Có hiệu lực theo thiết kế | Vai trò thực tế và liên kết supplier |
| C200 | Tài khoản tổng hợp, điều kiện thanh toán và trường bắt buộc | Đủ và đúng giá trị | Phần company code ở đích |
| Phần ngoài phạm vi | Các vai trò khác không được yêu cầu | Không phải điều kiện hoàn tất ca | Không đánh dấu lỗi chỉ vì chúng không có |

Nếu ERP-R chỉ làm logistics và được thiết kế không cần dữ liệu tài chính, thiếu C200 có thể là đúng phạm vi. Trong tình huống này, ERP-R phải thực hiện cả mua và ghi sổ hóa đơn nên C200 là điều kiện đã được giả định thống nhất.

Ma trận cần được chủ dữ liệu và đại diện các bộ phận liên quan xác nhận. Một quyết định phê duyệt dữ liệu chung không tự bao phủ các vai trò chưa được yêu cầu.

## 4. Tách các trạng thái trong chuỗi xử lý

```mermaid
flowchart LR
    A[Đã phê duyệt nội dung] --> B[Đã kích hoạt tại nguồn]
    B --> C[Được chọn để phân phối]
    C --> D[Đã tạo và gửi thông điệp]
    D --> E[Đích đã tiếp nhận]
    E --> F[Đã xử lý nghiệp vụ ở đích]
    F --> G[Đọc lại đủ vai trò và tổ chức]
    G --> H[Giao dịch kiểm chứng đạt]
```

Mỗi mũi tên là một điểm có thể dừng hoặc làm mất một phần dữ liệu.

| Trạng thái thấy được | Chứng minh được | Chưa tự chứng minh |
|---|---|---|
| Yêu cầu đã duyệt | Đúng nội dung trình đã được chấp nhận | Dữ liệu đã active hoặc đã gửi |
| Nguồn active | Thay đổi đã ghi tại nguồn | Đích đã nhận đúng phiên bản |
| Outbound thành công | Bước outbound được công cụ ghi nhận thành công theo nghĩa của nó | Mọi segment đã có hoặc đích đã ghi dữ liệu |
| Đã tiếp nhận kỹ thuật | Thông điệp đến kênh/endpoint tương ứng | Kiểm tra nghiệp vụ và cập nhật đích hoàn tất |
| Inbound xử lý thành công | Phạm vi thông điệp đó được xử lý theo log | Thông điệp có đủ nội dung nghiệp vụ đã yêu cầu |
| Đủ vai trò ở đích | Vai trò và phần dữ liệu đọc lại phù hợp | Mọi giao dịch liên quan đều đã kiểm thử |

Một thông điệp không chứa dữ liệu kế toán có thể được xử lý thành công mà không tạo phần kế toán. Đó là lý do phải đối chiếu nội dung với ma trận kỳ vọng, không chỉ dựa vào màu trạng thái.

## 5. Thu hồ sơ truy vết tối thiểu

```text
Yêu cầu thay đổi và nội dung được duyệt:
BP tại nguồn và định danh thực thể:
Phiên bản/thời điểm active tại nguồn:
Hệ thống/ngữ cảnh nguồn và đích:
Vai trò cùng phần tổ chức cần nhận:
Mã BP/supplier/customer tại đích nếu có:
Replication model/luồng phân phối thực tế:
Mã thông điệp và thời điểm của từng chặng:
Trạng thái kỹ thuật và nghiệp vụ:
Vai trò/phần tổ chức đã đọc lại tại đích:
Giao dịch kiểm chứng và lỗi chính xác:
Người phụ trách từng điểm còn thiếu:
```

Mã BP nguồn, BP đích và supplier ID có thể khác nhau hợp lệ. Không tìm đích chỉ bằng chuỗi mã nguồn rồi kết luận bản ghi chưa tồn tại.

Giữ key mapping cùng định danh hệ thống. SAP có tài liệu về trường hợp bản cập nhật bị xử lý như tạo mới do các vấn đề định danh/key mapping; vì vậy cần kiểm tra hướng create/change cùng liên kết khóa trước khi gửi lại. [Nguồn: SAP KBA 3789379](https://userapps.support.sap.com/sap/support/knowledge/en/3789379).

Chỉ giữ các trường nội dung cần phục vụ chẩn đoán theo quyền. Không đưa thông tin thanh toán hoặc dữ liệu cá nhân không liên quan vào bảng theo dõi chia sẻ rộng.

## 6. Khoanh vùng từ nguồn đến đích

### 6.1. Kiểm tra nội dung phê duyệt

Mở đúng yêu cầu và phần thay đổi, xác nhận:

- Tạo mới hay mở rộng BP đã có.
- Vai trò nào, C200/O200 hay tổ chức khác được chấp nhận.
- Giá trị được duyệt ở nhóm mua và kế toán.
- Có sửa nội dung sau phê duyệt hoặc có yêu cầu mới ghi đè không.

Nếu C200 chưa từng thuộc yêu cầu, đó là thiếu phạm vi đầu vào cần bổ sung đúng quy trình. Không gọi nó là lỗi truyền và gửi lại cùng dữ liệu với kỳ vọng tự xuất hiện.

### 6.2. Kiểm tra dữ liệu active tại nguồn

Đọc lại dữ liệu có hiệu lực, không chỉ dữ liệu còn trong yêu cầu/staging. So các vai trò và phần tổ chức với nội dung được duyệt.

Nếu nguồn thiếu phần đã duyệt, kiểm tra activation và thông báo kiểm tra. Không tiếp tục sửa lớp tích hợp khi nguồn chưa có dữ liệu cần gửi.

Nếu nguồn vừa có cập nhật sau lần phân phối gần nhất, cần xác định lần phân phối đang điều tra thuộc phiên bản nào. Một log thành công lúc 09:00 không chứng minh thay đổi lúc 10:00 đã sang đích.

### 6.3. Kiểm tra phạm vi chọn và nội dung gửi

Theo đúng cơ chế phân phối, kiểm tra:

- Đối tượng có được chọn cho ERP-R không.
- Bộ lọc có loại toàn bộ BP hoặc một phần dữ liệu cần thiết không.
- Luồng/đối tượng outbound có hỗ trợ các phần đang yêu cầu không.
- Quy tắc ánh xạ có bỏ, đổi tên hoặc chuyển sai mã vai trò/tổ chức không.
- Thông điệp đang xem là đầy đủ, delta hay loại dữ liệu khác.

SAP mô tả DRF có thể chọn đối tượng hoặc lọc các phần dữ liệu tùy kịch bản. Vì vậy, phải đọc ý nghĩa bộ lọc của implementation đang dùng; một bộ lọc BP role không nên bị suy đơn giản là công tắc xuất đúng một segment ở mọi kịch bản. [Nguồn: SAP Learning — cấu hình BP replication và filter](https://learning.sap.com/courses/integrating-sap-sales-and-service-cloud-version-2-with-sap-s-4hana-private-cloud/configuring-sap-s-4hana-for-business-partner-replication_e076db6f-1e74-41e4-940c-9f6fc1369cf4).

Nếu dùng DRF trong môi trường phù hợp, DRFLOG là một công cụ xem log phân phối; DRFIMG, DRFF hoặc DRFOUT có chức năng cấu hình/chọn/chạy phân phối khác nhau. Công cụ cụ thể phụ thuộc kiến trúc, không bắt buộc mọi BP đều dùng DRF hoặc SAP GUI. [Nguồn: SAP Help — Data Replication Framework](https://help.sap.com/docs/SUPPORT_CONTENT/carab/3362176074.html).

Xem trạng thái và nội dung là hoạt động phân tích. Thay bộ lọc hoặc chạy phân phối lại là thay đổi cần thực hiện theo phạm vi được giao sau khi đã khoanh nguyên nhân.

### 6.4. Kiểm tra xử lý inbound và phụ thuộc ở đích

Nếu nội dung cần thiết đã đến, kiểm tra kết quả nghiệp vụ cho chính thông điệp đó:

- Đích nhận đúng hệ thống/ngữ cảnh và định danh sender chưa.
- Mã vai trò, loại đối tác, grouping và liên kết supplier/customer có phù hợp không.
- C200/O200 và những giá trị danh mục tham chiếu đã tồn tại, đúng ánh xạ chưa.
- Có trường bắt buộc, format hoặc điều kiện kiểm tra khác ở đích không.
- Có lỗi đồng bộ BP với dữ liệu supplier/customer liên quan trong thiết kế S/4HANA không.
- Phần dữ liệu có bị khóa, bị giới hạn cập nhật hoặc chịu quy tắc nguồn có thẩm quyền khác không.

Không suy mọi thao tác BP đều có một bước CVI thủ công riêng cần chạy. Cơ chế đồng bộ nội bộ và nơi xem lỗi phải được xác nhận theo hệ thống. Đọc đúng log của kịch bản thay vì chạy một công cụ chuyển đổi khối lượng chỉ vì tên có chữ synchronization.

### 6.5. Đọc lại dữ liệu đích

Dùng tài khoản được phép xem đầy đủ phần cần kiểm tra. Xác nhận từng vai trò, thời gian hiệu lực, company code, purchasing organization, giá trị bắt buộc và các trạng thái chặn.

Nếu người dùng chỉ thiếu quyền nhìn C200, bổ sung bằng chứng từ người có quyền. Không tạo thêm C200 hoặc gửi lại dữ liệu chỉ vì màn hình của một người bị giới hạn.

## 7. Tình huống theo dõi xuyên suốt

### 7.1. Phạm vi đã được chấp nhận

CR105 mở rộng nhà cung cấp tại nguồn cho đơn vị ERP-R:

| Nội dung | Giá trị học tập |
|---|---|
| Nguồn quản trị | GOV-A |
| ERP nhận | ERP-R |
| BP nguồn | BP-S125 |
| BP đích đã được ánh xạ | BP-R725 |
| Supplier ID đích | SUP325 |
| Vai trò cần dùng | FLVN01 và FLVN00 theo thiết kế |
| Phạm vi mua | O200 |
| Phạm vi kế toán | C200 |
| Điều kiện thanh toán | PT30, đã được xác nhận ý nghĩa trong bài |
| Tiền tệ đơn mua | VND |
| Tài khoản tổng hợp | Giá trị được kế toán xác nhận cho C200, không ấn định số hiệu |

Nguồn đã có dữ liệu đúng và CR105 đã hoàn tất activation. Supplier ID SUP325 liên kết với BP-R725, không được xem là một thực thể mới chỉ vì khác mã nguồn.

### 7.2. Hiện tượng ở đích

Người mua tạo được đơn cho O200. Kế toán không hoàn tất bước hóa đơn cần dùng dữ liệu nhà cung cấp tại C200. Khi người có quyền đọc lại đích:

| Nhóm | Quan sát |
|---|---|
| BP chung BP-R725 | Có và đúng thực thể |
| FLVN01/O200 | Có và đủ dữ liệu cần cho ca mua |
| FLVN00/C200 | Chưa có phần cần dùng |
| Key mapping | Trỏ đúng BP-S125 → BP-R725 và SUP325 theo mô hình |
| Trạng thái outbound/inbound của M01 | Thành công trong phạm vi nội dung M01 |

Chưa thể kết luận nguyên nhân chỉ từ bảng này. Cần lần theo thông điệp và nguồn.

### 7.3. Bằng chứng khoanh vùng

Bộ bằng chứng giả định sau được thu cho cùng phiên bản dữ liệu:

1. Active tại GOV-A chứa FLVN01/O200 và FLVN00/C200, đúng nội dung CR105.
2. Phần dữ liệu trước quy tắc chuyển đổi của luồng phân phối có đủ hai nhóm.
3. M01 sau chuyển đổi chỉ có dữ liệu chung và mua hàng O200; không có phần kế toán C200 cần thiết.
4. ERP-R xử lý M01 thành công đúng nội dung đã nhận.
5. Quy tắc chuyển đổi được triển khai vốn chỉ dành cho trường hợp đích mua hàng, chưa được mở rộng theo phạm vi mới đã chấp nhận.

Với bộ bằng chứng này, nguyên nhân đã được xác định ở **phạm vi tạo/chuyển đổi thông điệp**, không phải dữ liệu active nguồn, không phải lỗi mạng và không phải key mapping.

Không khái quát nguyên nhân này cho mọi trường hợp thiếu FLVN00. Nếu M01 đã có đủ C200 nhưng đích từ chối vì tài khoản tham chiếu chưa có, nguyên nhân và cách xử lý sẽ nằm ở nơi khác.

### 7.4. Xử lý có phạm vi

Functional cùng người phụ trách tích hợp và kế toán thống nhất:

- Mở rộng quy tắc luồng cho đúng phần đã được CR105 chấp nhận.
- Kiểm tra ánh xạ vai trò, C200 và các thuộc tính liên quan theo tài liệu interface thực tế.
- Xác nhận không làm thay đổi các đích khác vốn chỉ cần dữ liệu chung/mua hàng.
- Chuẩn bị thông điệp cập nhật phù hợp trạng thái đích và semantics giao diện.
- Chạy lại đúng BP/đích theo quyền được giao, giữ liên kết với lần M01 và lỗi đã xác định.

Không bỏ toàn bộ bộ lọc hoặc phát lại hàng loạt BP để giải quyết một bản ghi. Không tạo BP-R726 thay cho BP-R725. Không sửa tay C200 ở ERP-R như giải pháp lâu dài nếu nguồn quản trị phải làm chủ dữ liệu đó.

Nếu có phương án sửa khẩn ở đích được chính sách cho phép, phải ghi rõ nội dung, thẩm quyền, cách đồng bộ lại nguồn và ngăn lần phân phối sau ghi đè trái quyết định. Đây là ngoại lệ cần quản lý, không thay cho sửa nguyên nhân.

## 8. Gửi lại phải hiểu update, delta và thứ tự

Trước reprocess hoặc resend, xác nhận:

- Đang tiếp tục một thông điệp đã lỗi hay tạo lần phân phối mới từ dữ liệu active hiện tại.
- Khóa đích và hướng tạo/sửa đúng.
- Nội dung gửi có thuộc cùng phiên bản yêu cầu đã duyệt không.
- Các trường không có trong payload được hiểu là không thay đổi hay xóa, theo đúng interface.
- Có chỉ báo danh sách đầy đủ, delete hoặc giới hạn cập nhật làm thay đổi ý nghĩa không.
- Có thông điệp cũ đang chờ có thể đến sau và ghi đè dữ liệu mới không.

Không lấy một payload XML/JSON cũ, thêm trường theo phỏng đoán rồi gửi vào đích. Dùng cơ chế được hỗ trợ và kiểm chứng cấu trúc/ngữ nghĩa theo phiên bản interface.

Tiêu chí mục tiêu khi gửi lại:

```text
Vẫn một thực thể nguồn và một BP đích theo key mapping.
Không tạo thêm supplier/customer trái thiết kế.
Phần O200 đã đúng không bị mất hoặc đổi ngoài yêu cầu.
Phần C200 được bổ sung đúng.
Có thể truy được yêu cầu, dữ liệu nguồn và thông điệp đã áp dụng.
```

Một lần gửi lại thành công cũng cần đọc lại dữ liệu; không đóng sự cố chỉ từ log mới có màu xanh.

## 9. Kiểm chứng giao dịch sau khi đủ vai trò

### 9.1. Bộ dữ liệu học tập

Dùng một ca mua nhập kho tại ERP-R:

| Dữ kiện | Giá trị |
|---|---|
| Company code / purchasing organization | C200 / O200 |
| Plant / storage location | P200 / S001, quan hệ đã hợp lệ |
| Nhà cung cấp | SUP325, liên kết BP-R725 |
| Vật tư / đơn vị | VT01 / chiếc |
| Lượng nhận | 40 chiếc |
| Giá mua và định giá giả định | 250.000 VND/chiếc |
| Hóa đơn cần ghi sổ | 30 chiếc, cùng đơn giá |

Giả định không thuế, phí, ngoại tệ, chênh lệch giá, tồn đầu, xuất kho, hủy hoặc nghiệp vụ khác. Giá trị nhận bằng lượng nhân đơn giá; kỳ và các dữ liệu vật tư/tài khoản phù hợp. Chưa thanh toán.

Ca này thực hiện sau khi dữ liệu được đọc lại đầy đủ. Không cố ghi sổ hóa đơn trước sửa bằng một supplier khác để vượt lỗi.

### 9.2. Ba mức chấp nhận

**Mức dữ liệu:** ERP-R có FLVN01/O200 và FLVN00/C200; PT30, tiền tệ và tài khoản tổng hợp theo quyết định được duyệt. Các giá trị trước đã đúng giữ nguyên.

**Mức mua hàng:** đơn mua dùng đúng SUP325/O200/C200/P200, các dữ liệu mặc định cần thiết được kiểm tra. Tạo đơn thành công không phải bằng chứng duy nhất cho mức kế toán.

**Mức kế toán:** nhận hàng và hóa đơn có tham chiếu tạo đúng bút toán, công nợ gắn đúng supplier và C200.

### 9.3. Lượng và giá trị kỳ vọng

```text
Giá trị nhận = 40 × 250.000 = 10.000.000 VND.
Giá trị hóa đơn = 30 × 250.000 = 7.500.000 VND.
Lượng đã nhận chưa có hóa đơn = 40 - 30 = 10 chiếc.
Giá trị tương ứng = 2.500.000 VND.
```

| Sự kiện | Nợ | Có |
|---|---|---|
| Nhận 40 chiếc | Hàng tồn kho 10.000.000 | GR/IR 10.000.000 |
| Hóa đơn 30 chiếc | GR/IR 7.500.000 | Phải trả SUP325/C200 7.500.000 |

Kết quả cuối ca:

| Đại lượng | Mong đợi |
|---|---:|
| Tồn VT01 tại P200/S001 | 40 chiếc |
| Giá trị tồn theo giả định | 10.000.000 VND |
| Phải trả chưa thanh toán | Có 7.500.000 VND |
| GR/IR của chuỗi | Có 2.500.000 VND |

GR/IR chưa về không là phù hợp với 10 chiếc chưa có hóa đơn, không phải bằng chứng vai trò còn thiếu. Không tạo thêm hóa đơn để “làm sạch” số dư nếu đề chỉ có 30 chiếc.

Số hiệu tài khoản phải được lấy từ môi trường và thiết kế. Chi tiết supplier và tài khoản tổng hợp không phải hai khoản nợ độc lập để cộng lại.

### 9.4. Điều kiện thanh toán và chứng từ đã có

Kiểm tra PT30 theo đúng ý nghĩa đã xác nhận và nguồn mặc định trên hóa đơn/đơn. Nếu có baseline date hoặc quy tắc ghi đè, dùng giá trị thật trên chứng từ để tính kỳ vọng.

Đừng suy sửa BP sẽ tự thay điều kiện của chứng từ đã được tạo trước. Những chứng từ đang mở cần được đánh giá theo cơ chế sao chép/cập nhật và chính sách riêng. Quyền cập nhật BP và quyền thay đổi chứng từ kế toán cũng là hai phần khác nhau.

## 10. Bảng theo dõi theo đích và từng phần dữ liệu

| Yêu cầu/BP | Đích | Nhóm | Nguồn active | Đã gửi đúng phiên bản | Đích xử lý | Đọc lại | Kiểm giao dịch |
|---|---|---|---|---|---|---|---|
| CR105/BP-S125 | ERP-R | Chung | Đạt | Đạt | Đạt | Đạt | Nhận diện đúng |
| CR105/BP-S125 | ERP-R | FLVN01/O200 | Đạt | Đạt | Đạt | Đạt | Mua đạt |
| CR105/BP-S125 | ERP-R | FLVN00/C200 | Đạt | Sau sửa: đạt | Sau sửa: đạt | Sau sửa: đạt | Hóa đơn đạt |
| Cùng BP | Đích khác nếu có | Theo phạm vi riêng | Ghi riêng | Ghi riêng | Ghi riêng | Ghi riêng | Theo yêu cầu |

Không dùng một trạng thái “BP đồng bộ thành công” cho toàn bộ đích và mọi vai trò. Một đích có thể hoàn tất trong khi đích khác chưa nhận; một nhóm mua có thể đủ trong khi nhóm kế toán thiếu.

Phần không thuộc phạm vi cần ghi “không áp dụng” có lý do, tránh biến nó thành lỗi còn treo hoặc ngược lại bỏ thiếu dữ liệu bắt buộc.

## 11. Phân loại nguyên nhân và chuyển đúng người

| Bằng chứng | Nhóm nguyên nhân có thể kết luận | Người phối hợp |
|---|---|---|
| Nội dung chưa được yêu cầu/duyệt | Phạm vi đầu vào thiếu | Người yêu cầu, chủ dữ liệu |
| Đã duyệt nhưng nguồn active chưa đủ | Activation hoặc dữ liệu nguồn | Data steward, chuyên gia dữ liệu và người phụ trách hệ thống |
| Nguồn đủ nhưng đối tượng không được chọn | Lựa chọn/phạm vi phân phối | Functional và người quản lý replication |
| Nguồn đủ, payload sau ánh xạ thiếu | Tạo nội dung/ánh xạ | Functional và tích hợp |
| Payload đúng nhưng đích từ chối giá trị | Validation, danh mục hoặc điều kiện đích | Chủ dữ liệu đích và chuyên gia liên quan |
| Đích có BP nhưng liên kết supplier/customer chưa phù hợp | Đồng bộ nội bộ hoặc key mapping theo thiết kế | Chuyên gia BP/CVI/tích hợp phù hợp |
| Dữ liệu đích đủ, người dùng không xem được | Quyền hoặc ngữ cảnh truy cập | Người phụ trách quyền |
| Dữ liệu đủ nhưng hóa đơn vẫn lỗi | Quy trình/tài khoản/kỳ hoặc điều kiện khác | Kế toán và functional quy trình |

Một bảng chuyển giao tốt có khóa, thông điệp, thời điểm, nội dung thiếu và bằng chứng. Tránh chuyển câu “BP lỗi” mà không chỉ phần nào và ở chặng nào.

Functional không cần tự sửa mọi cấu hình kỹ thuật, nhưng cần chịu trách nhiệm làm rõ kỳ vọng nghiệp vụ và xác nhận bản sửa đã giải quyết đúng phạm vi.

## 12. Bộ kiểm thử cho cơ chế theo dõi và khôi phục

Các ca độc lập cần dữ liệu riêng; không thay cấu hình rộng hoặc vai trò của BP đang vận hành để tạo lỗi.

| Ca | Biến thể | Kết quả cần kiểm chứng |
|---|---|---|
| T01 | Phê duyệt và active đủ hai nhóm, luồng đúng | Đích có đúng chung + mua + kế toán theo ma trận |
| T02 | Đã duyệt nhưng activation nguồn lỗi | Theo dõi dừng ở nguồn; chưa thông báo sẵn sàng tại đích |
| T03 | Payload chỉ có dữ liệu chung/mua | Đích có thể xử lý thành công nhưng trạng thái nghiệp vụ vẫn thiếu kế toán |
| T04 | Payload đủ, mã tổ chức ở đích chưa hợp lệ | Log chỉ rõ phần bị từ chối; không nhầm là lỗi mạng |
| T05 | Người kiểm tra không có quyền C200 | Người có quyền đọc lại xác định dữ liệu thật; không tạo mở rộng trùng |
| T06 | Gửi lại cùng sự kiện | Một BP/supplier theo mapping, không tạo mã mới |
| T07 | Phân phối cập nhật bổ sung C200 | O200 giữ đúng, C200 đủ và giao dịch hóa đơn đạt |
| T08 | Thông điệp cũ tới sau thông điệp mới | Không ghi đè trái quy tắc thứ tự; có cách phát hiện/xử lý |
| T09 | Một đích cần tài chính, đích khác chỉ cần logistics | Trạng thái và nội dung theo từng đích, không mở rộng ngoài phạm vi |
| T10 | BP có vai trò khách hàng ngoài phạm vi yêu cầu | Không tự thêm/bỏ vai trò không liên quan khi sửa nhà cung cấp |
| T11 | Dữ liệu đích đủ nhưng lỗi kỳ/tài khoản khi ghi sổ | Phân loại đúng là lỗi giao dịch khác, tiếp tục xử lý đúng chủ sở hữu |

Nếu công cụ không có một trạng thái nghiệp vụ tổng hợp, vẫn có thể lập bảng theo dõi có kiểm soát. Tuy nhiên, cần xác định ai cập nhật, nguồn bằng chứng và cách tránh đóng sai ca.

## 13. Những cách xử lý dễ làm vấn đề lớn hơn

| Cách làm | Hậu quả |
|---|---|
| Tạo BP mới ở đích vì mã nguồn tìm không thấy | Trùng danh tính và mất key mapping |
| Thêm mọi vai trò cho mọi đích | Phát sinh dữ liệu ngoài phạm vi và lỗi không cần thiết |
| Tắt toàn bộ bộ lọc rồi gửi lại hàng loạt | Mở rộng ảnh hưởng vượt bản ghi đang sửa |
| Sửa tay đích không lưu quyết định nguồn | Dữ liệu lệch và có thể bị ghi đè ở lần đồng bộ sau |
| Chỉ nhìn HTTP/transport thành công | Bỏ sót thiếu payload hoặc lỗi nghiệp vụ |
| Chạy lại thông điệp cũ khi dữ liệu nguồn đã đổi | Có thể áp phiên bản lỗi thời hoặc ghi đè dữ liệu mới |
| Dùng supplier khác để hoàn tất hóa đơn | Công nợ sai đối tượng, không còn kiểm đúng BP |
| Coi GR/IR còn số dư là bằng chứng BP chưa đủ vai trò | Nhầm phần hàng chưa có hóa đơn với lỗi dữ liệu chủ |

Mỗi thao tác sửa cần bám vào bằng chứng đã khoanh vùng. Nếu chưa biết thiếu ở nguồn, luồng hay đích, tiếp tục đọc và đối chiếu trước khi thay đổi.

## 14. Bài tập tự đối chiếu

Một yêu cầu CR210 đã phê duyệt mở rộng BP-S210 sang ERP-X cho C300/O300. Nguồn active có đủ FLVN00/C300 và FLVN01/O300. ERP-X có BP-X410 và dữ liệu mua O300, nhưng kế toán báo chưa dùng được nhà cung cấp tại C300.

Bạn thu được:

- Key mapping đúng BP-S210 → BP-X410 và supplier tương ứng.
- Thông điệp M10 được tạo trước thời điểm nguồn bổ sung C300.
- M10 không có phần C300, inbound xử lý thành công.
- Chưa tìm thấy lần phân phối nào sau khi C300 active.

Sau khi sửa đúng nguyên nhân, ca kiểm giao dịch độc lập có nhận 20 chiếc, giá 400.000 VND/chiếc và hóa đơn 15 chiếc cùng giá. Không thuế/phí/ngoại tệ/chênh lệch, chưa thanh toán, giá trị nhận bằng lượng nhân giá.

Hãy trả lời trước khi xem phần đối chiếu:

1. M10 thành công có chứng minh phần C300 đã đồng bộ không?
2. Có đủ căn cứ kết luận mapping đã bỏ C300 không?
3. Bước theo dõi nào cần làm tiếp trước khi gửi lại?
4. Sau ca giao dịch, giá trị tồn, phải trả và GR/IR là bao nhiêu?
5. Có cần tạo BP mới ở ERP-X không?

### Tự đối chiếu

M10 thành công chỉ áp dụng dữ liệu của lần M10, vốn trước cập nhật C300. Chưa có căn cứ kết luận mapping bỏ C300 vì dữ liệu đó chưa active lúc M10 được tạo.

Cần kiểm phiên bản mới đã đủ nguồn, phạm vi chọn cho ERP-X, sự kiện kích hoạt/phân phối sau cập nhật và trạng thái đang chờ. Sau khi xác định không có lần hợp lệ đang xử lý, dùng cơ chế cập nhật được phép cho đúng BP/đích, rồi kiểm payload, inbound và đọc lại C300.

```text
Giá trị nhận = 20 × 400.000 = 8.000.000 VND.
Giá trị hóa đơn/phải trả = 15 × 400.000 = 6.000.000 VND.
Lượng nhận chưa có hóa đơn = 5 chiếc.
GR/IR còn Có = 8.000.000 - 6.000.000 = 2.000.000 VND.
```

Tồn là 20 chiếc trị giá 8.000.000 VND theo giả định chưa có xuất. Phải trả supplier đúng tại C300 là Có 6.000.000 VND. Không cần tạo BP mới; dữ liệu cần bổ sung trên đối tượng đã được ánh xạ.

## 15. Tiêu chí đóng tình huống

Có thể đóng khi nội dung được phê duyệt đã có hiệu lực tại nguồn, đúng phiên bản được phân phối đến đúng đích, dữ liệu đích đủ vai trò cùng phạm vi tổ chức và giao dịch đại diện đáp ứng kỳ vọng. Các lần gửi lại phải giữ một danh tính đúng, không ghi đè ngoài yêu cầu và có thể truy từ quyết định đến dữ liệu cùng chứng từ.

Kết luận cần nêu cụ thể BP nào, đích nào và nhóm dữ liệu nào đã hoàn tất. Nhờ tách phê duyệt, activation, xử lý thông điệp và kiểm chứng nghiệp vụ, functional có thể giải thích vì sao một BP nhìn thấy ở đích vẫn chưa sẵn sàng, đồng thời xác nhận đúng thời điểm đơn vị nhận có thể tiếp tục quy trình.