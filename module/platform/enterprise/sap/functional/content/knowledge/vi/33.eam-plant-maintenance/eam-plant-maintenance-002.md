# Phân biệt thay thiết bị tại cùng vị trí với chuyển một thiết bị sang vị trí lắp đặt mới

Trong SAP_FUNCTIONAL, một thay đổi hiện trường chỉ được coi là ghi nhận đúng khi dữ liệu chủ, lịch sử lắp đặt và chứng từ liên quan cùng mô tả một sự kiện. Bài này thuộc Quản lý bảo trì SAP EAM/PM, tập trung vào hai trường hợp dễ bị nhầm:

- **Thay thiết bị tại cùng vị trí:** giữ vị trí chức năng, đổi đối tượng vật lý đang thực hiện chức năng đó.
- **Chuyển một thiết bị sang vị trí mới:** giữ đối tượng vật lý, thay quan hệ lắp đặt của nó.

Đây là hướng dẫn phân tích và kiểm thử trên môi trường học tập. Tên ứng dụng, trường và thao tác có thể khác giữa SAP ERP, SAP S/4HANA và từng cấu hình. Không suy ra rằng một tên nút giống nhau luôn có cùng ý nghĩa nghiệp vụ.

## Mục tiêu

Sau bài học, người học có thể:

1. Chọn đúng đối tượng giữ nguyên và đối tượng thay đổi trong mỗi tình huống.
2. Mô tả trạng thái trước, sau và khoảng thời gian tháo/lắp.
3. Kiểm tra ảnh hưởng đến lịch sử bảo trì, số đo, vật tư và chi phí mà không tự động chuyển dữ liệu của thiết bị cũ sang thiết bị khác.
4. Lập bộ bằng chứng để phân biệt ghi nhận đúng với việc chỉ sửa mô tả cho giống hiện trường.

## 1. Ba khái niệm không được dùng thay nhau

| Khái niệm | Câu hỏi nó trả lời | Cách hiểu trong bài |
|---|---|---|
| Equipment, thiết bị | Đang nói đến cá thể vật lý nào? | EQ-01 là một cá thể cần theo dõi bảo trì riêng |
| Functional location, vị trí chức năng | Cá thể đó thực hiện chức năng ở đâu trong cấu trúc kỹ thuật? | FL-01 là vị trí lắp đặt được nêu trong tình huống |
| Quan hệ lắp đặt theo thời gian | Thiết bị nào ở vị trí nào trong giai đoạn nào? | Liên kết EQ-01 với FL-01 không nhất thiết kéo dài suốt đời thiết bị |

SAP dùng equipment để quản lý riêng một đối tượng bảo trì và ghi nhận các giai đoạn sử dụng tại vị trí chức năng. Vì vậy, cùng kiểu máy hoặc cùng mô tả không đủ để kết luận là cùng equipment. Xem [SAP Help: Equipment](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/2ac7fe29a0c94cdd88fb80c2cb9f7758/a4c6b853dcfcb44ce10000000a174cb4.html?locale=en-US).

Trong kiểm thử, cần đọc mã equipment cùng dữ liệu nhận diện hiện trường như số sê-ri và biển máy theo quy tắc doanh nghiệp. Không đổi thông tin nhận diện của EQ-01 để làm cho hồ sơ cũ “trở thành” một máy khác. Ngược lại, khi chính EQ-01 được di chuyển, không tạo equipment mới chỉ vì nó có vị trí mới.

**Phân biệt thêm:** trường phòng, địa chỉ hoặc mô tả vị trí không thay thế quan hệ với functional location. Sửa câu mô tả “đã chuyển máy” không phải là bằng chứng rằng lịch sử tháo/lắp đã được cập nhật.

## 2. So sánh theo bản chất nghiệp vụ

| Tiêu chí | Thay tại cùng vị trí | Chuyển cùng thiết bị |
|---|---|---|
| Đối tượng giữ nguyên | Vị trí chức năng | Equipment |
| Đối tượng thay đổi | Equipment đang lắp | Vị trí chức năng của equipment |
| Thao tác logic | Tháo thiết bị cũ, lắp thiết bị khác vào vị trí đó | Tháo thiết bị khỏi vị trí cũ, lắp chính nó vào vị trí mới |
| Lịch sử cần đọc | Những thiết bị lần lượt phục vụ cùng vị trí | Các vị trí lần lượt sử dụng cùng thiết bị |
| Dấu hiệu nhận diện chính | Có ít nhất hai cá thể thiết bị khác nhau | Một cá thể xuất hiện ở hai giai đoạn vị trí |
| Lỗi điển hình | Ghi thiết bị mới bằng mã của thiết bị cũ | Tạo mã thiết bị mới cho chính máy vừa chuyển |

**Bẫy thuật ngữ trên giao diện:** tài liệu SAP dùng “Replacement” từ hồ sơ functional location cho việc đổi thiết bị tại vị trí; từ hồ sơ equipment, thuật ngữ này còn có thể chỉ tháo thiết bị và lắp ngay nó sang functional location khác. Phải đọc đối tượng đang mở và trường đích, không dịch riêng tên chức năng rồi quyết định nghiệp vụ. Xem [SAP Help: Equipment at Functional Locations](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/2ac7fe29a0c94cdd88fb80c2cb9f7758/fe78bb53707db44ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2025.002).

Một functional location không mặc nhiên chỉ được lắp một equipment. Trong bài kiểm thử, nếu yêu cầu vị trí chỉ có một thiết bị đang phục vụ, phải kiểm tra cả cấu hình lẫn kết quả thay thế; không dùng quy tắc này làm giả định cho mọi hệ thống SAP.

## 3. Xác định giao dịch trước khi sửa dữ liệu

Có thể dùng chuỗi câu hỏi sau:

1. **Sau công việc có còn đúng cá thể vật lý ban đầu không?**
   - Có: giữ equipment đó.
   - Không: xác định equipment của cá thể thay vào.
2. **Chức năng được thực hiện tại cùng functional location không?**
   - Có, nhưng cá thể đổi: thay thiết bị tại cùng vị trí.
   - Không, nhưng cá thể giữ nguyên: chuyển thiết bị.
3. **Chỉ sửa lỗi nhập liệu hay có thay đổi vật lý thật?**
   - Sửa lỗi cần căn cứ hồ sơ gốc và quy trình chỉnh sửa được duyệt.
   - Thay đổi thật cần thời điểm tháo/lắp thực tế.
4. **Có cấp thiết bị cha không?**
   - Nếu có, xác định đang thay cả cụm hay chỉ một thiết bị con. Không vô tình làm đứt cấu trúc của cả cụm.

Hai tình huống ngoài phạm vi thay/chuyển đơn giản:

- EQ-01 được tháo đi sửa rồi trở lại FL-01: vẫn là EQ-01, nhưng cần thể hiện khoảng không lắp nếu có ghi nhận tháo thực tế.
- Chỉ đổi tên hiển thị FL-01 mà không thay vị trí chức năng thực tế: cần phân tích quy tắc dữ liệu chủ; không tự coi là di chuyển máy.

Các quyết định này là tiêu chí thiết kế kiểm thử, không phải lời khuyên bỏ qua quy trình phê duyệt của nhà máy.

## 4. Chuẩn bị một bộ dữ liệu trước thay đổi

Trước khi thao tác trên bản sao kiểm thử, lập ảnh chụp trạng thái:

| Nhóm dữ liệu | Bằng chứng tối thiểu |
|---|---|
| Nhận diện | Equipment, số sê-ri nếu áp dụng, trạng thái, functional location hiện tại |
| Cấu trúc | Thiết bị cha/con, danh sách thiết bị ở vị trí nguồn và đích |
| Tổ chức | Nhà máy bảo trì, bộ phận lập kế hoạch, work center, cost center |
| Thời gian | Thời điểm thực tế dự kiến tháo, lắp; thời điểm nhập hệ thống |
| Theo dõi kỹ thuật | Điểm đo, số đo gần nhất, kế hoạch bảo trì và điều kiện đến hạn |
| Chứng từ mở | Thông báo, lệnh bảo trì, đặt trước vật tư, dịch vụ chưa hoàn tất |
| Tích hợp | Có quản lý vật tư/sê-ri, tồn kho và tài sản cố định hay không |

Kiểm tra điều kiện lắp: loại equipment phải cho phép lắp đặt; functional location phải cho phép lắp equipment; quy tắc lắp riêng lẻ phải phù hợp. Với SAP GUI on-premise, có thể dùng IE03 để xem và IE02 để thay đổi equipment nếu vai trò cho phép; bản Fiori phải chọn ứng dụng được triển khai. Xem [SAP Learning: Using Equipment and Serial Numbers](https://learning.sap.com/courses/exploring-business-processes-in-sap-s-4hana-asset-management/using-equipment-and-serial-numbers_edd6b2ef-0a26-4eb9-8e0b-b1f8ee03e41c).

Không lập equipment hoặc vị trí đích bằng phỏng đoán để vượt qua bước chuẩn bị. Nếu chưa có mã đích được duyệt, vẫn có thể hoàn tất phân tích nghiệp vụ, nhưng chưa đủ điều kiện thực hiện thay đổi dữ liệu chủ.

## 5. Quy trình A: thay thiết bị tại cùng vị trí

### 5.1. Đích kiểm thử

Trước thay đổi:

> FL-01 đang được phục vụ bởi EQ-01.

Sau thay đổi giả lập:

> FL-01 được phục vụ bởi thiết bị dự phòng đã có hồ sơ riêng; EQ-01 không còn lắp tại FL-01 kể từ thời điểm tháo.

“Thiết bị dự phòng” ở đây là vai trò trong bài tập, không phải một mã dữ liệu chủ đã được cung cấp.

### 5.2. Các bước logic

1. Đối chiếu EQ-01 với máy thực tế cần tháo và xác định thiết bị thay vào.
2. Kiểm tra thiết bị thay vào có đang lắp nơi khác hay không; giải quyết quan hệ nguồn trước nếu có.
3. Từ cấu trúc của FL-01, chọn đúng equipment cần thay, không chọn nhầm các thiết bị khác ở cùng vị trí.
4. Dùng chức năng thay phù hợp hoặc chuỗi tháo/lắp được hệ thống hỗ trợ.
5. Xác nhận thời điểm hiệu lực và dữ liệu đề xuất.
6. Lưu rồi đọc lại từ cả FL-01, EQ-01 và hồ sơ thiết bị thay vào.

Tài liệu SAP ERP mô tả chức năng Replace equipment từ hồ sơ functional location, cho phép kiểm tra thiết bị trước/sau và nhập thời gian lắp khác thời gian hệ thống. Đường dẫn menu cụ thể chỉ là tham khảo cho phiên bản đó. Xem [SAP Help: Replacing Equipment](https://help.sap.com/docs/SAP_ERP/f0e0dd7850e64947aa66a647f8d3af09/0a79bb53707db44ce10000000a174cb4.html).

### 5.3. Điều kiện đạt

- Mã FL-01 giữ nguyên.
- Hai equipment vẫn là hai hồ sơ nhận diện độc lập.
- Giai đoạn sử dụng EQ-01 tại FL-01 kết thúc đúng căn cứ.
- Thiết bị thay vào có giai đoạn lắp mới phù hợp.
- Không xóa lịch sử của EQ-01 và không gán số đo của EQ-01 cho máy thay.
- Đã xác định EQ-01 đi đâu tiếp theo: chờ sửa, chuyển kho hoặc phương án khác có phê duyệt. Tháo khỏi vị trí không tự chứng minh rằng đã nhập kho hay thanh lý.

Không ép thời điểm tháo và lắp trùng nhau nếu thực tế có khoảng dừng giữa hai việc. Nếu nghiệp vụ dùng chức năng thay tức thời, phải bảo đảm cách ghi đó phù hợp sự kiện thực tế.

## 6. Quy trình B: chuyển chính thiết bị sang vị trí mới

### 6.1. Đích kiểm thử

Trước thay đổi:

> EQ-01 đang lắp tại FL-01.

Sau thay đổi giả lập:

> Chính EQ-01 đã rời FL-01 và được lắp tại vị trí chức năng mới được phê duyệt.

Vị trí mới chưa được cấp mã trong dữ liệu NM-06. Không hiểu nội dung này thành chỉ thị thay đổi EQ-01 thật hoặc tự tạo mã đích.

### 6.2. Các bước logic

1. Đọc EQ-01 để xác nhận quan hệ lắp hiện tại và cấu trúc cha/con.
2. Đọc vị trí đích, kiểm tra khả năng lắp và các equipment đã có ở đó.
3. Ghi tháo EQ-01 khỏi vị trí nguồn theo thời điểm thực tế.
4. Ghi lắp EQ-01 vào vị trí đích; giữ khoảng vận chuyển/chờ nếu hai thời điểm khác nhau.
5. Kiểm tra dữ liệu được đề xuất từ vị trí mới trước khi lưu.
6. Đọc lại EQ-01 và danh sách thiết bị của cả vị trí nguồn, đích.

SAP cho phép thực hiện lắp/tháo từ hồ sơ equipment. Việc tạo mục trong usage list phụ thuộc thiết lập hệ thống; do đó bài kiểm thử phải xác nhận kết quả lịch sử thực tế thay vì chỉ nhìn thông báo lưu thành công. Xem [SAP Help: Installing/Dismantling from the Equipment Master Record](https://help.sap.com/docs/SAP_ERP_SPV/f0e0dd7850e64947aa66a647f8d3af09/0d79bb53707db44ce10000000a174cb4.html).

### 6.3. Điều kiện đạt

- EQ-01 không bị đổi sang mã equipment khác.
- Vị trí nguồn không còn hiển thị EQ-01 là thiết bị đang lắp sau thời điểm tháo.
- Vị trí đích hiển thị EQ-01 từ thời điểm lắp.
- Lịch sử thể hiện đúng thứ tự, không tạo hai quan hệ lắp đồng thời mâu thuẫn cho chính EQ-01.
- Lịch sử trước khi chuyển vẫn truy được.
- Thông tin tổ chức và đối tượng nhận chi phí cho công việc tiếp theo được kiểm tra riêng.

Chỉ xem trạng thái hiện tại sẽ không phát hiện việc người dùng nhập sai thời điểm lắp. Cần truy cả quan hệ đang có và các giai đoạn trước đó.

## 7. Kiểm soát thời gian và dữ liệu kế thừa

### 7.1. Tách ba loại thời điểm

| Thời điểm | Ý nghĩa | Bằng chứng |
|---|---|---|
| Sự kiện thực tế | Khi máy thật sự được tháo/lắp hoặc được đo | Biên bản, nhật ký ca, phiếu đo |
| Ghi hệ thống | Khi người dùng hoặc giao diện nhập dữ liệu | Dấu vết nhập/chỉnh sửa |
| Kiểm tra điều kiện | Khi chương trình/người dùng đánh giá dữ liệu đã có | Nhật ký lần kiểm tra |

Mô hình đối chiếu dùng trong bài:

> Vị trí hiện tại phải đúng; trình tự lịch sử cũng phải đúng; thông tin nào chưa có trong hệ thống ở thời điểm kiểm tra phải được nhận diện là nhập muộn.

Mốc đóng một giai đoạn và mở giai đoạn tiếp theo cần được diễn giải theo độ chính xác thời gian mà hệ thống hỗ trợ. Không tự sửa lịch sử bằng cách ghi đè trực tiếp vào bảng dữ liệu.

### 7.2. Không giả định mọi trường đều tự theo vị trí mới

SAP có cơ chế data origin để chỉ ra một số trường nhận dữ liệu từ đối tượng cấp trên hoặc được duy trì riêng. Vì vậy, khi lắp/chuyển, cần đọc nguồn dữ liệu của những trường liên quan, không chỉ so sánh giá trị đang hiển thị. Xem [SAP Help: Displaying and Changing Data Origin](https://help.sap.com/docs/sap_s4hana_on-premise/e98c7c41bbe8439e90daa5c114a7573b/6779bb53707db44ce10000000a174cb4.html).

Bảng quyết định kiểm thử nên ghi:

| Trường/quan hệ | Trước thay đổi | Sau thay đổi mong đợi | Nguồn và căn cứ |
|---|---|---|---|
| Functional location | FL-01 | Giữ hoặc đổi tùy nhánh | Biên bản thay/chuyển |
| Cost center | Giá trị đang có | Theo quyết định được duyệt | Quy tắc tổ chức, data origin |
| Điểm đo | Điểm gắn với đối tượng nào | Không gán nhầm sang cá thể khác | Cấu hình đo và hồ sơ thiết bị |
| Kế hoạch bảo trì | Đối tượng tham chiếu hiện tại | Xem xét cho thời kỳ tiếp theo | Chiến lược bảo trì |
| Lệnh đang mở | Tham chiếu và quy tắc quyết toán | Không tự viết lại lịch sử | Phạm vi công việc và phê duyệt |

Đây là danh sách rà soát nghiệp vụ, không khẳng định mọi trường trong bảng đều có cùng cơ chế kế thừa. Kế hoạch gắn với vị trí và kế hoạch gắn với thiết bị cần được đánh giá khác nhau.

## 8. Không nhầm thay đổi cấu trúc với giao dịch MM, FI và CO

Có bốn câu hỏi độc lập:

1. Thiết bị đang lắp ở đâu?
2. Nếu có quản lý vật tư/sê-ri, cá thể đó đang ở trạng thái tồn kho nào?
3. Thiết bị liên kết tài sản cố định nào, nếu có?
4. Chi phí công việc được tập hợp và quyết toán về đâu?

Một quan hệ lắp đặt đúng chưa đủ chứng minh cả bốn lớp đều đúng. Trong thiết kế kiểm thử, phải kiểm tra chứng từ tích hợp thực sự phát sinh hoặc xác nhận không có giao dịch nào được thiết kế phát sinh.

- Không mặc định tháo equipment là nhập một đơn vị vật tư vào kho.
- Không mặc định thay equipment là thanh lý tài sản cũ và vốn hóa tài sản mới.
- Không mặc định chuyển equipment làm thay đổi đối tượng nhận của mọi lệnh đã có.
- Không dùng sửa cost center trong hồ sơ thiết bị để giải thích một bút toán đã ghi trước đó.
- Không cộng lại chi phí bảo trì vào một lệnh sản xuất đã chốt giá thành chỉ vì hai đối tượng cùng thuộc nhà máy.

Nếu doanh nghiệp có tích hợp tự động, lưu tham chiếu chứng từ, số lượng/giá trị và kết quả đối chiếu. Nếu không có, ghi rõ bước nghiệp vụ cần thực hiện riêng theo quyền và phê duyệt tương ứng.

## 9. Bài tập NM-06: bảo vệ nhận diện EQ-01

### 9.1. Dữ kiện dùng trong bài

Nhà máy NM01, tháng 06/2026, giờ Việt Nam; bỏ qua thuế:

- EQ-01 đang tại FL-01, mốc bảo dưỡng là 2.000 giờ.
- Số đo trước là 1.995 giờ.
- Đo được 2.001 giờ lúc 16:00 ngày 21/06; nhập bù lúc 08:00 ngày 22/06.
- Lượt kiểm tra cuối ngày 21/06 chỉ thấy 1.995; lượt 08:15 ngày 22/06 thấy đã đến hạn.
- Bảo trì được bố trí trong khoảng dừng đã duyệt 12:00–13:00 ngày 22/06.
- Thông báo BT-22 dẫn đến lệnh PM-22.
- PM-22 xuất 2 phụ tùng, giá 150.000 đồng/chiếc, rồi trả 1.
- Công nội bộ 1,5 giờ × 200.000 đồng, gồm 30 phút chuẩn bị ngoài giờ dừng máy.
- Dịch vụ 250.000 đồng được xác nhận sau hoàn tất kỹ thuật, trước đóng nghiệp vụ.
- Tổng quyết toán về CC-01 là 700.000 đồng. Hóa đơn khớp không làm tăng chi phí lần nữa nếu chi phí đã được ghi khi nghiệm thu.

**Ranh giới dữ kiện:** tình huống gốc không nói EQ-01 đã được thay hay chuyển, không cấp mã thiết bị thay hoặc vị trí đích, không cấp số sê-ri. Do đó bảo trì đến hạn không đủ để kết luận phải đổi quan hệ lắp đặt.

### 9.2. Yêu cầu tự làm

**Phần bắt buộc từ dữ kiện gốc**

1. Giải thích vì sao lần kiểm tra cuối ngày 21/06 và lần 08:15 ngày 22/06 có thể cho kết quả khác nhau mà không cần giả định máy bị thay.
2. Xác định EQ-01 có cần đổi mã hay đổi FL-01 chỉ vì số đo tăng từ 1.995 lên 2.001 hay không.
3. Tính chi phí PM-22, chỉ rõ số lượng phụ tùng thực dùng.
4. Nêu bằng chứng phải có trước khi kết luận đã xảy ra thay thiết bị hoặc chuyển vị trí.

**Hai nhánh giả định để thiết kế kiểm thử**

Khôi phục cùng trạng thái ban đầu trước mỗi nhánh. Đây là hai phương án độc lập, không ghép thành diễn biến thật của NM-06.

- **Nhánh A:** giả sử được duyệt tháo EQ-01 và lắp một thiết bị dự phòng tại FL-01. Lập bảng trước/sau và danh sách dữ liệu còn thiếu để thao tác.
- **Nhánh B:** giả sử được duyệt chuyển chính EQ-01 từ FL-01 tới một vị trí mới. Lập bảng trước/sau và cách chứng minh không tạo equipment trùng.

Không tự đặt mã cho các đối tượng còn thiếu, không tự gán giờ tháo/lắp và không sửa số đo 2.001 thành số khởi đầu của máy thay. Trong cả hai nhánh, giải thích vì sao chưa được tự chuyển 700.000 đồng của PM-22 sang một đối tượng khác.

## 10. Tự đối chiếu

### 10.1. Dữ kiện gốc

- Cuối ngày 21/06, hệ thống chưa có số đo nhập bù; lần kiểm tra nhìn thấy 1.995.
- Đến 08:15 ngày 22/06, số đo 2.001 đã có trong hệ thống. Chênh lệch so mốc 2.000 là **1 giờ vượt mốc**, không phải 6 giờ quá hạn.
- Mức tăng từ số đo trước là **6 giờ**. Hai phép trừ trả lời hai câu hỏi khác nhau.
- Chỉ từ các số đo không suy ra thay equipment, chuyển vị trí hoặc đặt lại bộ đếm.

Chi phí đối chiếu:

| Thành phần | Tính toán | Thành tiền |
|---|---|---:|
| Phụ tùng thực dùng | (2 − 1) × 150.000 | 150.000 đồng |
| Công nội bộ | 1,5 × 200.000 | 300.000 đồng |
| Dịch vụ | Theo xác nhận | 250.000 đồng |
| Tổng | 150.000 + 300.000 + 250.000 | **700.000 đồng** |

Thời lượng công 1,5 giờ không mâu thuẫn khoảng dừng máy 1 giờ vì có 30 phút chuẩn bị ngoài khoảng dừng. Không sửa công xuống 1 giờ chỉ để hai số bằng nhau. Không thêm 250.000 đồng lần nữa khi hóa đơn khớp khoản dịch vụ đã ghi chi phí.

### 10.2. Kết quả logic hai nhánh

| Điểm kiểm tra | Nhánh A: thay tại FL-01 | Nhánh B: chuyển EQ-01 |
|---|---|---|
| Equipment sau thay đổi | Thiết bị dự phòng tại FL-01; EQ-01 được theo dõi riêng | Vẫn EQ-01 tại vị trí mới |
| FL-01 sau thay đổi | Có thiết bị thay vào | Không còn EQ-01 sau thời điểm tháo |
| Hồ sơ đo của EQ-01 | Không biến thành hồ sơ của máy dự phòng | Vẫn truy được cho EQ-01 |
| Cần bổ sung | Mã thiết bị thay, nhận diện, trạng thái nguồn, thời điểm tháo/lắp và phê duyệt | Mã vị trí đích, điều kiện lắp, thời điểm tháo/lắp và phê duyệt |
| Chi phí PM-22 | Giữ căn cứ công việc đã ghi; không tự chuyển sang máy thay | Không tự đổi đối tượng nhận chỉ vì EQ-01 đổi vị trí |

700.000 đồng quyết toán về CC-01 là kết quả đã cho của bài. Thay đổi giả định về cấu trúc không tự tạo căn cứ đảo hoặc phân bổ lại khoản này. Các nhánh cũng không làm phát sinh chi phí bổ sung khi chưa có dữ kiện.

## 11. Những lỗi cần bắt trong kiểm thử

| Lỗi | Vì sao nguy hiểm | Cách phát hiện và hướng xử lý |
|---|---|---|
| Đổi số sê-ri EQ-01 thành máy mới | Trộn hai cá thể vào một lịch sử | So hồ sơ hiện trường, nhật ký thay đổi; xác định đúng equipment trước khi sửa theo phê duyệt |
| Chỉ sửa mô tả vị trí | Báo cáo cấu trúc có thể vẫn chỉ nơi cũ | Đọc quan hệ lắp và usage list từ hai phía |
| Tạo equipment mới cho EQ-01 vừa di chuyển | Chia đôi lịch sử một máy | Đối chiếu nhận diện vật lý và hồ sơ cũ |
| Chọn nhầm thiết bị trong danh sách FL-01 | Tháo sai đối tượng | So danh sách trước/sau với biên bản |
| Dùng giờ nhập thay giờ sự kiện | Sai lịch sử sử dụng | Đối chiếu biên bản, thời điểm hiệu lực và dấu vết ghi hệ thống |
| Giả định mọi dữ liệu theo vị trí mới | Có thể sai trách nhiệm bảo trì hoặc phân bổ chi phí | Kiểm tra data origin và kết quả từng trường |
| Xóa số đo cũ khi thay máy | Mất căn cứ đến hạn của EQ-01 | Giữ lịch sử EQ-01, xác lập hồ sơ riêng cho cá thể mới |
| Tháo/lắp lại chỉ để sửa báo cáo chi phí | Tạo sự kiện kỹ thuật không có thật | Tách xử lý lỗi dữ liệu, lỗi chứng từ và thay đổi vật lý |

Nếu một giao dịch tháo đã lưu nhưng bước lắp thất bại, không báo hoàn thành cả quy trình. Ghi nhận trạng thái đang tháo, lỗi gặp phải và xử lý tiếp hoặc khôi phục theo quy trình được duyệt. Không lặp mù toàn bộ chuỗi vì có thể làm sai thêm lịch sử.

## 12. Bộ bằng chứng chấp nhận

Một hồ sơ kiểm thử đầy đủ nên có:

- [ ] Mô tả rõ “giữ vị trí, đổi thiết bị” hay “giữ thiết bị, đổi vị trí”.
- [ ] Nhận diện thiết bị trước và sau, không chỉ ảnh chụp mô tả.
- [ ] Quan hệ nguồn/đích, danh sách thiết bị và cấu trúc cha/con trước thay đổi.
- [ ] Thời điểm thực tế tháo/lắp và thời điểm ghi hệ thống.
- [ ] Kết quả đọc lại sau lưu từ equipment và các functional location liên quan.
- [ ] Lịch sử sử dụng không mất giai đoạn trước và không chồng lắp mâu thuẫn.
- [ ] Điểm đo, kế hoạch bảo trì, lệnh mở và dữ liệu tổ chức đã được rà soát.
- [ ] Chứng từ MM/FI/CO thực tế được đối chiếu nếu có tích hợp.
- [ ] PM-22 vẫn đối chiếu đúng 700.000 đồng về CC-01 trong phạm vi bài.
- [ ] Các dữ liệu chưa được cấp mã hoặc chưa được duyệt được ghi là thiếu, không được tự bịa để kết thúc kiểm thử.

## Kết luận

Hãy bắt đầu bằng câu hỏi **đang giữ nguyên cá thể thiết bị hay giữ nguyên vị trí chức năng**. Thay tại chỗ bảo toàn vị trí và đổi thiết bị; di chuyển bảo toàn thiết bị và đổi quan hệ lắp đặt. Một kết quả đúng phải bảo toàn cả nhận diện, thời gian và chứng từ, không chỉ làm cho màn hình hiện tại trông hợp lý.
