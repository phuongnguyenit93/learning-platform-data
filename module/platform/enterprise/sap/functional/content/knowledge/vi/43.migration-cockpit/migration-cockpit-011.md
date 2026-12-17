# Diễn tập nạp lại trên môi trường thử khi một nhóm đối tác thiếu dữ liệu bắt buộc

## 1. Mục tiêu và giới hạn bài học

Trong phạm vi **SAP_FUNCTIONAL**, dữ liệu chủ đối tác phải đủ để các chứng từ tài chính, mua hàng và bán hàng dùng đúng khách hàng hoặc nhà cung cấp. Một lượt nạp báo thành công về kỹ thuật chưa chứng minh công nợ thuộc đúng người, đúng hạn thanh toán và đúng tài khoản.

Bài học thuộc chương **Di chuyển dữ liệu với Migration Cockpit**, tập trung vào một nhánh thử có chủ đích: bỏ một trường bắt buộc của BP-B, ghi nhận sự từ chối, sửa dữ liệu và nạp lại theo phụ thuộc. Người học cần chứng minh được:

- Đối tượng nào bị lỗi, tại bước nào và những khoản mở nào phải chờ.
- Dữ liệu nào đã thực sự tồn tại ở đích, không suy ra chỉ từ số dòng trong tệp.
- Thứ tự sửa và tải lại không tạo thêm đối tác hoặc khoản mở trùng.
- Sau sửa, khóa nguồn, đối tác, số tiền, hạn thanh toán và tài khoản đều khớp.

Chỉ thực hiện kế hoạch này trong **môi trường thử có thể đặt lại**, với bộ dữ liệu và quyền được phê duyệt. Bài không hướng dẫn thao tác trên hệ thống đang vận hành. Trong CD-09, nhánh Migration Cockpit dùng cho phương án triển khai mới; nhánh chuyển đổi hệ thống có công cụ, nhật ký và cách kiểm chứng riêng. **Không dùng bài này để nạp lại bằng Migration Cockpit vào hệ thống vừa chuyển đổi.**

Tên ứng dụng, mẫu nhập, migration object và chức năng xử lý lại phụ thuộc phiên bản SAP S/4HANA, hình thức triển khai và phương án di chuyển. Khi dùng lab thật, phải đọc tài liệu của đúng đối tượng và đúng phiên bản, không coi các nhãn trong bài là chuỗi nút bấm áp dụng cho mọi hệ thống.

## 2. Hiểu đúng “thiếu trường” và “nạp lại”

### 2.1. Bốn lớp cần phân biệt

| Lớp | Ví dụ trong bài | Câu hỏi phải trả lời |
|---|---|---|
| Dữ liệu đầu vào | Dòng khách B-09 dùng để tạo BP-B | Trường bắt buộc có giá trị hợp lệ, được chủ dữ liệu xác nhận không? |
| Migration object | Đối tượng di chuyển dữ liệu khách hàng/đối tác phù hợp với phạm vi lab | Tài liệu quy định cấu trúc, điều kiện tiên quyết và giới hạn gì? |
| Migration object instance | Một đơn vị nghiệp vụ được công cụ xử lý | Khóa nào nối dữ liệu đầu vào với thông báo và đối tượng đích? |
| Dữ liệu nghiệp vụ đã ghi | Hồ sơ đối tác, vai trò khách hàng, khoản mở FI | Đã tạo thực sự, tạo đủ phạm vi hay mới chỉ nằm trong vùng trung gian? |

Một đối tác có thể trải trên nhiều dòng cấu trúc: dữ liệu chung, công ty, vai trò hoặc dữ liệu tổ chức. Vì vậy, “một dòng lỗi” không đương nhiên có nghĩa chỉ một dòng vật lý cần sửa. Phải kiểm tra toàn bộ đơn vị nghiệp vụ liên quan và các liên kết của nó.

Trong tài liệu SAP, màn hình Migration Object cung cấp tài liệu đối tượng, cấu trúc bảng, lịch sử và thông báo. Phần Dependencies cho biết đối tượng trước/sau trong phạm vi đã thêm vào dự án; một phụ thuộc không hiển thị không chứng minh rằng nó không cần thiết. Đây là cơ sở để lập thứ tự nạp, không thay thế việc kiểm tra điều kiện nghiệp vụ. [SAP Help: The Migration Object Screen](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/29193bf0ebdd4583930b2176cb993268/96a80316c2da4cb49b7903f0fabecd76.html).

### 2.2. Không đồng nhất ba thao tác

- **Sửa trước khi ghi đích:** sửa bản dữ liệu làm việc, xử lý lại phần chuẩn bị/ánh xạ/kiểm tra theo chức năng được hỗ trợ. Chưa có chứng từ đích để đảo.
- **Xử lý lại phần thất bại:** chỉ chọn những đơn vị chưa di chuyển thành công sau khi đã xác nhận trạng thái thực tế.
- **Diễn tập lại từ đầu:** khôi phục môi trường thử về điểm nền đã xác minh, rồi chạy lại bộ đầu vào đã đóng phiên bản.

Xóa tệp tải lên, xóa dữ liệu trung gian hoặc tạo dự án mới **không phải bằng chứng rằng dữ liệu nghiệp vụ đã được xóa**. Bài không giả định Migration Cockpit có một nút đặt lại chung cho mọi đối tượng. Nếu đã tạo sai ở đích, dùng thủ tục phục hồi môi trường thử hoặc xử lý nghiệp vụ được hỗ trợ cho chính đối tượng đó, có phê duyệt và bằng chứng.

## 3. Bộ dữ kiện CD-09 dùng cho nhánh thử

Công ty CT09 sử dụng VND, chốt nguồn lúc **20:00 ngày 30/09/2026, giờ Việt Nam**. Các số tiền dưới đây tính bằng **triệu đồng**, trừ khi ghi rõ khác. Trong tệp nạp thật phải theo đơn vị tiền của mẫu; chẳng hạn 80 triệu đồng là 80.000.000 VND, không tự nhập giá trị 80 nếu mẫu yêu cầu VND.

| Khóa khoản mở nguồn | Khách nguồn | Đối tác đích đúng | Số tiền | Hạn thanh toán | Trạng thái tại lúc chốt |
|---|---|---|---:|---|---|
| AR-01 | A-09 | BP-A | 80 | 25/09/2026 | Quá hạn |
| AR-02 | B-09 | BP-B | 50 | 12/10/2026 | Chưa đến hạn |

Khóa AR-01 và AR-02 là khóa truy vết nguồn của bài. Chúng không nhất thiết trùng số chứng từ FI được SAP cấp. Hồ sơ đối chiếu phải giữ liên kết từ khóa nguồn đến chứng từ đích, gồm các thành phần cần để định danh chứng từ trong hệ thống lab.

Các mốc kiểm soát toàn bộ bộ CD-09:

- Phải thu 130; phải trả 70.
- Tồn kho 60; nguyên giá tài sản 120; hao mòn lũy kế 30; tiền gửi 40; vốn 250.
- Bảng cân đối thử có tổng Nợ và tổng Có đều 350.
- Giá trị còn lại tài sản là 90, bằng 120 trừ 30, không phải khoản cần cộng thêm vào sổ cái.
- Nếu khoản mở đã tạo số dư tài khoản đối chiếu, không nạp thêm số dư tổng tương ứng.

Nhánh thử thiếu trường chỉ thay đổi tính đầy đủ của dữ liệu chủ BP-B. **Không đổi số tiền, hạn thanh toán, khóa nguồn hoặc ánh xạ để làm cho lượt thử đi qua.**

### Trường bắt buộc trong bài tập

Bộ tình huống không ấn định phiên bản, migration object hay tên trường kỹ thuật của SAP. Bài dùng ký hiệu **F_REQ** cho “trường của BP-B đã được xác nhận là bắt buộc trong mẫu và cấu hình môi trường thử”. F_REQ không phải tên trường SAP.

Để giải bài trên giấy, chỉ cần dùng hai trạng thái:

| Bản dữ liệu | BP-A | BP-B |
|---|---|---|
| Bản đúng được phê duyệt | Đủ dữ liệu bắt buộc | F_REQ có giá trị hợp lệ |
| Bản thử lỗi | Không thay đổi | F_REQ để trống, các khóa khác giữ nguyên |

Khi triển khai lab, người phụ trách phải điền vào hồ sơ: tên trường nghiệp vụ, tên kỹ thuật, cấu trúc chứa trường, lý do bắt buộc, giá trị đúng và người xác nhận. Nếu chưa xác định được một trường phù hợp, dừng bước gây lỗi; không đoán một trường rồi kết luận công cụ không kiểm tra.

Một ví dụ có phạm vi cụ thể từ SAP: khi duy trì người liên hệ trong đối tượng khách hàng, họ của người liên hệ là bắt buộc, kể cả đối tác chính là tổ chức. Đây chỉ là minh họa lỗi theo cấu trúc được dùng, không phải yêu cầu thêm người liên hệ vào BP-B của CD-09. [SAP KBA 3598150](https://userapps.support.sap.com/sap/support/knowledge/en/3598150).

## 4. Chuẩn bị điểm nền và trách nhiệm

### 4.1. Điều kiện để bắt đầu

1. Ghi rõ hệ thống/client thử, công ty CT09 và phạm vi dữ liệu được phép thay đổi.
2. Tạo hoặc xác nhận điểm phục hồi **trước khi nạp nhóm BP-A/BP-B và các khoản mở liên quan**. Nếu bắt đầu từ bản đã có BP-B, việc bỏ trường trong một tệp mới có thể chỉ gây lỗi trùng hoặc không đi vào luồng tạo mới cần thử.
3. Giữ bản nguồn chốt 20:00 ở trạng thái không sửa. Tạo bản làm việc có phiên bản và bản riêng dùng gây lỗi.
4. Khóa ánh xạ đúng: A-09 → BP-A, B-09 → BP-B; giữ nguyên khóa AR-01, AR-02. Kiểm tra chuẩn hóa không làm hai mã khách trở thành cùng khóa 09.
5. Xác nhận các điều kiện tiên quyết của đối tượng: cấu hình tổ chức, tài khoản, vai trò và dữ liệu tham chiếu cần dùng. Chỉ coi dữ liệu chủ hoàn tất khi phạm vi cần cho khoản mở đã sẵn sàng.
6. Tách tài khoản thực hiện, người kiểm tra và người ký nghiệp vụ. Chuẩn bị quyền xem thông báo và xem dữ liệu đích; không cấp thêm quyền rộng để né lỗi.
7. Chặn các luồng thử khác có thể đồng thời tạo đối tác, ghi công nợ hoặc làm thay đổi số dư đối chiếu.

### 4.2. Hồ sơ đầu vào của một lượt

| Mục | Nội dung tối thiểu |
|---|---|
| Nhận diện | Mã lượt, nhánh thử, ngày giờ bắt đầu, hệ thống/client |
| Bộ dữ liệu | Phiên bản nguồn, phiên bản bản làm việc, số đơn vị nghiệp vụ dự kiến |
| Đối tượng | Migration object, phương án nạp, phiên bản mẫu và cấu trúc dùng |
| Quy tắc | Bảng ánh xạ, quy tắc chuẩn hóa, hồ sơ F_REQ |
| Điểm nền | Mã bản phục hồi và kết quả xác minh, dữ liệu đích trước thử |
| Phụ thuộc | Đối tượng trước/sau, khoản mở nào bị chặn khi BP-B chưa đủ |
| Kiểm soát | Người thực hiện, người kiểm tra, tiêu chí dừng và tải lại |

Với nhóm thử này, đếm **hai khách hàng nghiệp vụ và hai khoản phải thu**. Số dòng trong tệp hoặc số thông báo có thể khác hai do cấu trúc dữ liệu và nhiều lỗi trên cùng đối tác.

## 5. Lượt thử âm: chứng minh BP-B bị chặn đúng cách

Đặt mã nhánh riêng, chẳng hạn **CD09-BP-MISS**. Không ghi đè nhật ký R1/R2 của nhánh kiểm tra hoán đổi khách hàng.

### Bước 1. Ghi nhận lỗi có chủ đích

Từ bản đúng, tạo bản thử chỉ bỏ F_REQ của BP-B. Lưu bảng khác biệt với đúng thay đổi này. Người kiểm tra xác nhận BP-A không đổi, ánh xạ AR-02 vẫn là BP-B và không có sửa số tiền.

Nếu kiểm tra trước tải đã phát hiện F_REQ trống, vẫn lưu kết quả đó. Trong diễn tập có phê duyệt, có thể đưa bản lỗi vào quy trình kiểm tra phù hợp của môi trường thử để quan sát cơ chế từ chối. Không sửa cấu trúc mẫu, tắt kiểm tra hoặc thay cấu hình chỉ để đẩy lỗi sang bước sâu hơn.

### Bước 2. Quan sát bước đầu tiên từ chối

Chuẩn bị dữ liệu, hoàn thành các công việc ánh xạ cần thiết và chạy kiểm tra/mô phỏng theo luồng của đối tượng. Ghi nhận lỗi ở đúng nơi nó xuất hiện:

- Tải tệp hoặc chuẩn bị dữ liệu.
- Kiểm tra dữ liệu hay xử lý ánh xạ.
- Mô phỏng.
- Ghi dữ liệu đích, nếu lỗi chỉ xuất hiện tại bước này trong lab.

Không bắt buộc cùng một lỗi phải luôn xuất hiện ở mô phỏng. Việc mẫu chặn thiếu trường ngay khi tải lên cũng là một kết quả kiểm soát hợp lệ.

Theo tài liệu quy trình Migration Cockpit cho SAP S/4HANA Cloud Public Edition, mô phỏng không ghi dữ liệu vào hệ thống đích. Vì vậy, “mô phỏng thành công” và “đã tạo BP-B” phải là hai trạng thái riêng trong biên bản. [SAP Help: The Migration Process](https://help.sap.com/docs/SAP_S4HANA_CLOUD/d5699934e7004d048c4801b552f3b013/b3fd91a776ea496fa79368613228fa8b.html).

### Bước 3. Lưu lỗi gắn với khóa

Với mỗi lỗi, ghi mã/thông báo thực tế, mức độ, thời điểm, bước xử lý, khóa đối tác nguồn, cấu trúc/trường và phạm vi ảnh hưởng. Không tự bịa một mã thông báo SAP cho F_REQ.

Phân loại nguyên nhân trước khi sửa:

| Nhóm nguyên nhân | Bằng chứng cần tìm | Hướng xử lý |
|---|---|---|
| Thiếu giá trị tại nguồn làm việc | F_REQ trống tại đúng cấu trúc của B-09 | Bổ sung từ dữ liệu đã được chủ dữ liệu xác nhận |
| Lỗi ánh xạ | Có giá trị nguồn nhưng không ra giá trị đích hợp lệ | Sửa quy tắc/giá trị ánh xạ, đánh giá các đối tượng cùng dùng |
| Thiếu dữ liệu tham chiếu | Giá trị có nhưng chưa tồn tại/không hợp lệ ở đích | Hoàn thành điều kiện tiên quyết, rồi kiểm tra lại |
| Thiếu phạm vi đối tác | Có dữ liệu chung nhưng vai trò/phạm vi công ty cần dùng chưa đủ | Kiểm tra cấu trúc và điều kiện của đối tượng, không chỉ xem mã BP có tồn tại |
| Lỗi mẫu/cấu hình không khớp | Mẫu và trạng thái trường của đích không thống nhất | Xác minh phiên bản và cấu hình với người phụ trách trước khi tải lại |

Không đổi trường bắt buộc thành tùy chọn và không dùng giá trị giả để làm xanh trạng thái. Những cách đó làm mất mục đích của diễn tập.

### Bước 4. Đóng cổng phụ thuộc

Khi BP-B chưa đủ điều kiện, **không nạp AR-02**. Không chuyển khoản này sang BP-A và không bỏ khỏi phạm vi ký đối chiếu. Trong bài này, lựa chọn kiểm soát mặc định là giữ cả lô công nợ hai khoản cho đến khi nhóm dữ liệu chủ hoàn tất.

Nếu phương án lab cho phép xử lý độc lập, BP-A hoặc AR-01 có thể đã được ghi. Khi đó ghi chính xác những gì đã ghi để phục vụ tải lại chọn lọc. Không giả định cả migration object luôn thành công hoặc thất bại nguyên khối.

Trước khi kết thúc lượt lỗi, kiểm tra đích:

- BP-B có chưa, có đủ vai trò/phạm vi hay chỉ tồn tại một phần?
- Có chứng từ nào mang khóa nguồn AR-02 hay ghi nhầm vào BP khác không?
- BP-A/AR-01 đã ghi thật hay chỉ mô phỏng?
- Có tác vụ còn chạy hoặc kết quả chưa xác định không?

Nếu phát hiện tạo một phần hoặc kết quả không rõ, đánh dấu **cần điều tra**, giữ cổng phụ thuộc đóng và không gửi lại toàn bộ dữ liệu ngay.

## 6. Sửa và chọn đúng chiến lược tải lại

### 6.1. Sửa ở nơi gây ra lỗi

Giữ nguyên bản lỗi và nhật ký CD09-BP-MISS. Tạo bản sửa có phiên bản mới, bổ sung giá trị hợp lệ của F_REQ từ nguồn được xác nhận. Kiểm tra lại toàn bộ cấu trúc của BP-B, không chỉ ô được báo đầu tiên.

Người kiểm tra so sánh bản sửa với bản lỗi: thay đổi đúng trường cần sửa; khóa B-09, đích BP-B và các dữ liệu liên kết không bị thay. Nếu cần sửa ánh xạ, ghi rõ ai sửa, lý do và phạm vi bị ảnh hưởng.

SAP cảnh báo việc xóa giá trị ánh xạ có thể gây lỗi hoặc dữ liệu không nhất quán khi nhiều đối tượng dùng chung, kể cả giá trị hệ thống tạo cho đánh số nội bộ. Vì vậy không xóa toàn bộ bảng ánh xạ như một mẹo “làm sạch lỗi”. [SAP Help: Deleting Mapping Values](https://help.sap.com/docs/PRODUCT_ID/d5699934e7004d048c4801b552f3b013/505053c25daa4e6fbb0cf84b845783ca.html?locale=en-US&state=PRODUCTION&version=latest).

### 6.2. Quyết định tải lại dựa trên trạng thái đích

| Trạng thái đã xác minh | Chiến lược cho diễn tập |
|---|---|
| Mới chuẩn bị/mô phỏng, chưa ghi dữ liệu nghiệp vụ | Dùng bản sửa, xử lý lại các bước cần thiết theo công cụ; kiểm tra lại trước khi ghi đích |
| BP-A đã ghi đủ, BP-B thất bại và không có phần tạo dở | Chỉ xử lý đơn vị BP-B chưa thành công theo chức năng được hỗ trợ; không coi BP-A là bản ghi mới |
| BP-B đã tồn tại nhưng thiếu một phần phạm vi | Xác minh cách bổ sung/sửa được đối tượng hỗ trợ; không mặc nhiên gửi lại luồng tạo mới |
| Có chứng từ hoặc đối tác sai đã ghi, hoặc không chứng minh được trạng thái sạch | Dừng tải lại; dùng quy trình phục hồi/xử lý hợp lệ đã phê duyệt, rồi xác minh điểm nền |
| Muốn lặp lại nguyên bộ thử từ đầu | Khôi phục điểm nền đã định, xác nhận cả dữ liệu nghiệp vụ lẫn trạng thái/ánh xạ công cụ phù hợp trước lượt mới |

Trong bài, có thể chọn **phục hồi điểm nền trước nạp** để diễn tập lại toàn bộ hai BP và hai khoản mở. Đây là lựa chọn của môi trường thử có thể đặt lại, không phải lời khẳng định mọi hệ thống có thể xóa dữ liệu nghiệp vụ sau nạp bằng cùng một chức năng.

Giữ nhật ký và báo cáo ra ngoài phạm vi bị đặt lại trước khi phục hồi. Không khôi phục môi trường đang có công việc của nhóm khác mà chưa thống nhất phạm vi và thời gian.

### 6.3. Thứ tự tải lại

Luồng đề xuất cho nhánh đã chọn chiến lược:

```text
Xác minh điểm nền hoặc danh sách phần chưa ghi
    → sửa F_REQ và xác nhận dữ liệu/ánh xạ
    → hoàn thành điều kiện tiên quyết của BP-B
    → kiểm tra, mô phỏng lại phạm vi bị ảnh hưởng
    → ghi dữ liệu chủ và xác minh đủ phạm vi ở đích
    → cho phép nạp các khoản mở đang chờ
    → đối chiếu chi tiết, tổng hợp và khả năng chạy lại
```

Với cách đặt lại toàn bộ, thứ tự là dữ liệu chủ BP-A/BP-B hoàn tất trước AR-01/AR-02. Với cách tải lại chọn lọc, nếu AR-01 đã tồn tại đúng thì không nạp AR-01 thêm lần nữa. Sau khi BP-B được xác minh, mới xử lý AR-02 chưa ghi. Những đối tượng ngoài phạm vi sửa chỉ được chạy lại nếu kế hoạch đã xác định rõ lý do và cách tránh nạp trùng.

Không coi kiểm tra phần thiếu trường đã hết lỗi là đủ. Thay đổi dữ liệu hoặc ánh xạ có thể làm thay đổi kết quả liên quan, nên cần kiểm tra lại cả liên kết từ B-09 đến BP-B và khoản AR-02.

## 7. Đối chiếu sau tải lại

### 7.1. Cổng chất lượng từng khoản

Lập bảng nguồn-đích bằng khóa truy vết, không ghép chỉ theo số tiền:

| Thuộc tính | AR-01 phải đạt | AR-02 phải đạt |
|---|---|---|
| Đối tác | BP-A, truy về A-09 | BP-B, truy về B-09 |
| Số khoản mở có hiệu lực cho khóa nguồn | Đúng 1 | Đúng 1 |
| Số tiền lúc chốt | 80 | 50 |
| Hạn thanh toán | 25/09/2026 | 12/10/2026 |
| Phân loại tại lúc chốt | Quá hạn | Chưa đến hạn |
| Công ty, tiền tệ, tài khoản | Đúng CT09, VND và ánh xạ tài khoản đã duyệt | Đúng CT09, VND và ánh xạ tài khoản đã duyệt |
| Truy vết | Nối được khóa nguồn với chứng từ đích và lượt nạp | Nối được khóa nguồn với chứng từ đích và lượt nạp |

“Đúng 1” là một khoản nghiệp vụ có hiệu lực trong phạm vi bài. Nếu chọn thủ tục đảo thay vì phục hồi, lịch sử có thể có chứng từ gốc và chứng từ đảo; chúng phải được nối và giải thích, không đếm thành các khoản mở còn hiệu lực.

Quy ước chênh lệch là **đích trừ nguồn**:

- BP-A: số dư đích trừ 80.
- BP-B: số dư đích trừ 50.
- Tổng phải thu: số dư đích trừ 130.

Cả ba chênh lệch phải bằng 0. Ngoài ra, mỗi khóa phải khớp đối tác, số lượng khoản mở, số tiền và hạn thanh toán. Bài thử không cho phép sai khóa, sai số lượng hoặc sai tiền trên bất kỳ khoản mở nào.

### 7.2. Hai bằng chứng dễ bị hiểu sai

**Tổng 130 không chứng minh đúng đối tác.** Trong nhật ký R1 riêng của CD-09, hai khách từng bị hoán đổi: AR-01 sang BP-B và AR-02 sang BP-A. Khi đó BP-A có 50, chênh lệch âm 30; BP-B có 80, chênh lệch dương 30. Tổng vẫn là 130 nhưng khoản quá hạn thuộc sai khách. Lượt thử thiếu trường không được dùng để xóa hoặc thay thế bằng chứng R1 này.

**Sổ cái cân không chứng minh đủ công nợ.** Một lô nạp thiếu có thể vẫn tạo các chứng từ cân riêng lẻ. Trạng thái cân phải đi kèm việc đủ hai khoản, đủ dữ liệu chủ, đúng liên kết và khớp tài khoản đối chiếu. Khi đối chiếu toàn bộ CD-09 ở ảnh chốt, tiếp tục kiểm tra tổng Nợ/Có 350 và các số dư kiểm soát ở mục 3; không nạp thêm 130 vào tài khoản đối chiếu nếu đã sinh từ khoản mở.

### 7.3. Chứng minh tải lại không nhân đôi

Sau lượt sửa thành công, lập lại cùng bộ đầu vào trong **một nhánh thử có kiểm soát** theo cách công cụ và đối tượng hỗ trợ. Mục tiêu kiểm chứng là kết quả cuối vẫn đúng một khoản cho mỗi khóa nguồn, không phải ép công cụ phải tự bỏ qua mọi dữ liệu trùng.

Có hai phép thử khác nhau:

1. **Lặp từ điểm nền:** phục hồi đúng điểm trước nạp, chạy cùng phiên bản đầu vào và ánh xạ; kết quả phải tương đương.
2. **Gửi lại khi đích đã có dữ liệu:** nếu thử, phải có kế hoạch riêng và kiểm tra cơ chế ngăn trùng/xử lý lại thực tế. Không tự động coi cùng tên tệp hoặc cùng khóa trong tệp là bảo đảm chống trùng.

Ghi số khoản mở và số dư trước/sau. Nếu từ hai khoản thành bốn hoặc phải thu tăng từ 130 lên 260, dừng và lưu lỗi, không dùng bút toán bù để che việc nạp chồng.

Có thể kiểm tra nghiệp vụ tiếp nối trên bản sao sau R2 đã đúng: thử thu 20 cho AR-01. Kỳ vọng BP-A còn 60, BP-B vẫn 50, tiền gửi từ 40 lên 60. Chọn cách xử lý thanh toán phù hợp để đối chiếu số dư còn lại; không giả định mọi cách thanh toán đều giữ cùng hình thức dòng khoản mở. Giao dịch thử này phải được nhận diện riêng và **loại khỏi biên bản số dư chốt 20:00**.

## 8. Bài thực hành tự giải

### Đề bài

Dùng dữ kiện ở mục 3, không cộng các nhánh diễn tập với nhau:

1. Bạn khôi phục môi trường thử về điểm trước nạp. Bản lỗi của nhóm có hai khách, trong đó chỉ BP-B thiếu F_REQ. Bảng ánh xạ vẫn đúng. Hãy lập danh sách bằng chứng cần giữ khi công cụ từ chối BP-B ở mô phỏng.
2. Quy định của lượt này là chỉ nạp công nợ khi cả nhóm dữ liệu chủ được xác minh. Sau mô phỏng lỗi, được nạp AR-01 hoặc AR-02 chưa? Số tiền nào phải ghi vào bảng “kỳ vọng sau hoàn tất”?
3. Ở một biến thể độc lập, BP-A và AR-01 đã được ghi đúng trước khi phát hiện BP-B thất bại. Chọn tải lại chọn lọc, không đặt lại môi trường. Hãy nêu phạm vi cần xử lý tiếp và phạm vi không được nạp chồng.
4. Sau sửa, báo cáo đích có hai khoản tổng 130 nhưng BP-A 50, BP-B 80. F_REQ đã đủ. Lượt thử có đạt không? Tính chênh lệch theo đối tác và nêu dữ liệu phải kiểm tra.
5. Nêu tiêu chí đóng nhánh lỗi và tài liệu cần bàn giao. Thành công của nhánh thiếu trường có đủ để quyết định đưa hệ thống vào phục vụ không?

### Tự đối chiếu

**Câu 1:** Giữ bản nguồn, bản gây lỗi và khác biệt F_REQ; mã lượt, đối tượng/phiên bản mẫu, thời điểm và thông báo thực tế gắn B-09/BP-B; kết quả mô phỏng; dữ liệu đích trước/sau và danh sách khoản mở bị chặn. Không tuyên bố BP-A đã được tạo chỉ vì mô phỏng của BP-A thành công.

**Câu 2:** Chưa nạp cả hai khoản theo cổng đã quy định. Mục “kỳ vọng sau hoàn tất” vẫn là AR-01/BP-A 80, AR-02/BP-B 50, tổng 130. Đây không phải số dư thực tế sau lượt lỗi. Báo cáo tiến độ phải tách dữ liệu dự kiến, mô phỏng và đã ghi.

**Câu 3:** Xác nhận BP-B chưa có dữ liệu tạo dở; sửa và xử lý đơn vị BP-B chưa thành công, xác minh đủ phạm vi cần dùng, rồi nạp AR-02 chưa ghi. BP-A và AR-01 đã đúng không được đưa lại vào luồng tạo mới. Kết quả cuối: hai khoản có hiệu lực, phải thu 130, mỗi khóa nguồn đúng một lần.

**Câu 4:** Không đạt. BP-A chênh lệch 50 − 80 = −30; BP-B chênh lệch 80 − 50 = +30. Kiểm tra lại quy tắc chuẩn hóa, bảng ánh xạ, liên kết khóa nguồn với chứng từ, đối tác, hạn và tài khoản. Tổng tiền và việc đã bổ sung F_REQ không loại bỏ lỗi hoán đổi. Không nạp thêm hai khoản đúng lên trên hai khoản sai; xử lý bằng thủ tục hợp lệ của môi trường thử trước lượt mới.

**Câu 5:** Đóng nhánh khi lỗi tái hiện có bằng chứng, nguyên nhân được xác nhận, dữ liệu sửa được duyệt, tải lại đúng thứ tự, không tạo trùng và đối chiếu đạt. Chưa đủ để quyết định vận hành: còn số dư toàn bộ, phân quyền, kết nối, phục hồi, thời gian và nhân sự trực.

## 9. Bàn giao và liên hệ quyết định vận hành

Biên bản nhánh thử nên có ba phần tách biệt:

1. **Nhật ký kỹ thuật:** mã lượt, tệp/mẫu, đối tượng, thông báo, bước thất bại, thao tác xử lý lại, trạng thái đã ghi và liên kết chứng từ.
2. **Xác nhận nghiệp vụ:** trường được bổ sung và người duyệt; công nợ theo đối tác/chứng từ/hạn/tài khoản; số lượng khoản; số dư trước/sau và các khoản bị chặn.
3. **Kết luận dự án:** nhánh đạt/chưa đạt, điểm còn mở, thời gian thực tế và ảnh hưởng đến kế hoạch diễn tập.

Trưởng tài chính xác nhận công nợ và sổ cái; trưởng kho xác nhận lượng và giá trị trong phạm vi toàn bộ dữ liệu; trưởng vận hành xác nhận thời gian và khả năng phục hồi. Ban chỉ đạo quyết định cuối, không thay chữ ký nghiệp vụ bằng màn hình “hoàn tất”.

Trong đồng hồ CD-09, lúc 22:10 ước lượng sửa/chạy R2 40 phút và kiểm chứng 20 phút dẫn đến xác nhận lúc 23:10. Quay lui cần 45 phút khôi phục, 15 phút xác minh, 15 phút dự phòng; để phục vụ lại trước 00:00 ngày 01/10, mốc quyết định cuối là **22:45**. Nếu các điều kiện đó giữ nguyên, phải hoãn và bắt đầu khôi phục trước hoặc tại 22:45, không chờ lượt sửa tới 23:10. Đây là quyết định của diễn tập tổng thể, không phải thay đổi kết quả nhánh thử thiếu trường.

Ở lần diễn tập độc lập khác, R2 đúng khóa và giao dịch thử hoàn tất trước 22:35 vẫn chỉ được phê duyệt khi các cổng vận hành cùng đạt. Đơn ngoại tuyến OFF-09 phát sinh lúc 21:55 được theo dõi riêng, nhập đúng một lần trên hệ thống được chọn sau khi mở giao dịch; không cộng vào ảnh chốt 20:00.

### Danh sách kết thúc

- [ ] Lưu bản lỗi và bản sửa, không ghi đè nhật ký R1 hay lượt thử trước.
- [ ] Xác minh F_REQ đúng yêu cầu và đúng giá trị nghiệp vụ.
- [ ] Đối tác đã đủ phạm vi cần cho chứng từ phụ thuộc.
- [ ] Không còn tác vụ tải lại chưa xác định kết quả.
- [ ] AR-01 và AR-02 đúng khóa, đúng đối tác, tiền, hạn và tài khoản.
- [ ] Mỗi khóa nguồn có đúng một khoản nghiệp vụ có hiệu lực.
- [ ] Đối chiếu tổng và chi tiết cùng đạt; không nạp hai lần số dư tài khoản đối chiếu.
- [ ] Tách giao dịch thử và OFF-09 khỏi ảnh chốt.
- [ ] Người thực hiện, người kiểm tra và người ký kết luận được ghi rõ.

**Điểm cần nhớ:** Khi một nhóm đối tác thiếu dữ liệu bắt buộc, bước quyết định trước tải lại là xác minh trạng thái thực tế ở đích. Từ đó mới chọn sửa trước ghi, xử lý lại phần thất bại hay phục hồi điểm nền. Chỉ hoàn tất khi dữ liệu chủ, khoản mở và sổ cái khớp với nhau, không dừng ở việc thông báo lỗi đã biến mất.
