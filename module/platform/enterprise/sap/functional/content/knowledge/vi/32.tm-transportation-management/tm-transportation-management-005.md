# Ghép hai đơn cùng tuyến rồi tách chuyến khi phương tiện vượt tải trọng cho phép

## 1. Mục tiêu và phạm vi

Hai đơn đi cùng tuyến tạo cơ hội gom hàng, nhưng không tạo thêm tải trọng cho xe. Bài học này hướng dẫn người làm SAP Functional kiểm tra đề xuất gom hàng, phân bổ nhu cầu sang chuyến phù hợp và đối chiếu phần còn chờ vận chuyển trên SAP TM.

Sau bài học, người học cần làm được:

- Phân biệt gom nhu cầu để xem xét với chấp nhận cho hai đơn cùng đi trên một xe.
- Tính tải trên từng chặng, không chỉ nhìn tổng tải của cả kế hoạch.
- Tách kế hoạch vận tải mà vẫn giữ liên kết đến từng đơn nguồn.
- Không nhầm việc tách freight order với việc chia nhỏ lượng hàng trong freight unit.
- Giữ đúng nhu cầu chưa được phục vụ khi nhà vận tải từ chối chuyến thứ hai.
- Chứng minh lượng hàng không mất, không trùng và chưa bị ghi xuất chỉ vì đã lập kế hoạch.

Phạm vi là vận tải đường bộ, tập trung vào nhu cầu, công suất, freight unit và freight order. Không thực hiện giao dịch ngân hàng, không sửa công nợ và không hạch toán giá vốn trong bài này.

Đây là hướng dẫn học tập và bộ tiêu chí kiểm thử. Các tên màn hình, quyền hạn và cách kiểm tra công suất cần được đối chiếu với phiên bản SAP và cấu hình của môi trường thử; nội dung không phải biên bản đã chạy trên một hệ thống SAP thực tế.

## 2. Tình huống thực hành TM-08: hai đơn độc lập cùng tuyến

### 2.1. Dữ kiện dùng trong bài

Dùng nhánh **thử riêng tại kho và trên tuyến** của công ty TM01, kho K01, tháng 06/2026, giờ Việt Nam:

| Thành phần | Dữ kiện |
|---|---|
| Hai đơn độc lập | Cùng tuyến vận chuyển |
| Tải của đơn thứ nhất | 30 kg |
| Tải của đơn thứ hai | 25 kg |
| Khả năng chở của một xe | Tối đa 50 kg |
| Ngoại lệ cần thử | Nhà vận tải từ chối chuyến thứ hai |
| Cách xử lý ngoại lệ | Giữ 25 kg chờ phân công và cập nhật giờ dự kiến |

Trong phần trình bày, **đơn A** chỉ là nhãn cho đơn 30 kg; **đơn B** là nhãn cho đơn 25 kg. Đây không phải mã chứng từ SAP đã có trong dữ liệu. Khi chạy thử, phải ghi lại mã thực tế của từng đơn, từng dòng và từng nhu cầu vận tải.

Giả định kiểm tra tải của bài là hai lô cùng cần được chở trên một chặng chung trước khi dỡ. Mức 50 kg là lượng hàng được phép chở của xe trong phép thử, không phải tổng trọng lượng xe có cả tự trọng. Tải 30 kg và 25 kg được dùng trực tiếp làm tải tiêu thụ công suất trong bài tính.

Các dữ kiện sau **chưa được cung cấp**: số xe thực tế, lịch xe, thời gian chạy, thời gian bốc dỡ, thể tích hàng, quy cách bao gói và giờ hẹn cụ thể. Vì vậy:

- Có thể kết luận một xe chở đồng thời hai lô vượt giới hạn cân nặng.
- Có thể đề xuất tách hai chuyến theo tải 30 kg và 25 kg.
- Chưa thể khẳng định đã đủ xe, đã có giờ giao khả thi hoặc đã có nhà vận tải nhận cả hai chuyến.
- Không tự điền một giờ giao để biến kế hoạch đang chờ thành kế hoạch đã cam kết.

Nếu môi trường thử cần các trường bắt buộc bổ sung, người hướng dẫn phải cung cấp và đánh dấu chúng là dữ liệu thiết lập thử nghiệm. Không coi chúng là sự kiện sẵn có của tình huống TM-08.

### 2.2. Không cộng nhánh thử vào ca chính

Ca chính TM-08 có FO-81 chở DL-81 với 50 chiếc và FO-82 chở DL-82 với 25 chiếc; mỗi chiếc nặng 1 kg. Hai chuyến đó diễn ra vào các ngày riêng.

Nhánh 30 kg cộng 25 kg trong bài này là **phép thử độc lập**, không phải thay thế FO-81 bằng một chuyến 30 kg. Không sửa lượng giao của SO-08, không cộng 55 kg vào 75 chiếc đã giao và không suy ra có thêm một hóa đơn bán hàng.

Trước mỗi nhánh thử, khôi phục dữ liệu thử riêng về cùng trạng thái đầu. Lưu ảnh hoặc bản xuất trước khi thay đổi để không dùng kết quả của nhánh trước làm đầu vào cho nhánh sau.

## 3. Các đối tượng cần hiểu trước khi gom hàng

### 3.1. Đơn nguồn, freight unit và freight order

Một đơn bán hoặc một delivery thể hiện nghiệp vụ nguồn. Nhu cầu vận tải liên quan được lập kế hoạch thông qua các đối tượng của TM. Trong mô hình bài học:

| Đối tượng | Câu hỏi cần trả lời | Bằng chứng cần giữ |
|---|---|---|
| Đơn/dòng nguồn | Phải phục vụ đơn nào, lượng nào? | Mã đơn, dòng, lượng còn phải vận chuyển |
| Freight unit hoặc chặng của freight unit | Nhu cầu vận tải nào đang được phân công? | Mã FU, chặng, tải và tham chiếu nguồn |
| Freight order | Nhu cầu nào dự kiến đi cùng chuyến? | Mã FO, các nhu cầu được gán, điểm dừng và tải |
| Nguồn lực hoặc loại phương tiện | Công suất lấy từ đâu? | Giới hạn tải, đơn vị, tính sẵn sàng theo mô hình sử dụng |
| Phản hồi nhà vận tải | Chuyến đã được nhận hay còn chờ? | Mã tham chiếu, kết quả và thời điểm phản hồi |

Không mặc định một đơn luôn sinh đúng một FU hoặc một đơn luôn có đúng một FO. Hãy kiểm tra các dòng và chặng thực tế của môi trường thử.

Trong tài liệu SAP S/4HANA về lập kế hoạch thủ công, nhu cầu vận tải được phân công cho công suất, tạo ra các chứng từ công suất như freight order. Transportation Cockpit là nơi thực hiện quá trình này; công cụ kiểm tra không thay thế trách nhiệm đối chiếu của người lập kế hoạch. [SAP Help: Manual Planning](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/754ad382eed9479db61ef1cf5876fc0b.html?version=2025.002)

### 3.2. Gom vào cùng chuyến không bắt buộc gộp FU

Có hai thao tác khác nhau:

1. **Gom kế hoạch:** xét nhiều nhu cầu để xếp cùng FO hoặc cùng hành trình.
2. **Gộp FU:** thay đổi cấu trúc nhu cầu, đưa lượng từ FU này sang FU khác.

Đối với bài 30 kg và 25 kg, giữ nguyên danh tính hai nhu cầu sẽ giúp kiểm tra không mất đơn và xử lý riêng đơn B khi chuyến thứ hai bị từ chối. Không cần gộp hai FU thành một FU 55 kg chỉ để thử gom chuyến.

Tương tự, khi bỏ đơn B khỏi chuyến dự kiến, hãy xác định có thể **bỏ phân công nhu cầu khỏi FO** rồi phân công lại hay không. Không gọi việc đó là chia nhỏ đơn B nếu lượng 25 kg của B vẫn đi nguyên vẹn.

Tài liệu SAP TM mô tả chức năng tách/gộp FU và các điều kiện như địa điểm, thời gian, tính tương thích và khả năng chia lượng. Đây là chức năng thay đổi nhu cầu, không phải yêu cầu bắt buộc của mọi lần tách chuyến. Đối chiếu chức năng tương ứng trên phiên bản đang dùng trước khi áp dụng. [SAP Help: Creation and Editing of Freight Units](https://help.sap.com/docs/SAP_TRANSPORTATION_MANAGEMENT/54cf405c9d9e4c96bf091967ea29d6a7/2e86e6dc652b4f4aa4ac39c2d88595ca.html)

## 4. Chứng minh quá tải trước khi đổi kế hoạch

### 4.1. Phép tính tối thiểu

Nếu A và B cùng nằm trên xe ở một thời điểm của chặng chung:

```text
Tải phải chở = tải A + tải B
Giới hạn sử dụng = 50 kg
Tải còn trống = giới hạn sử dụng - tải phải chở
Tỷ lệ sử dụng = tải phải chở / giới hạn sử dụng × 100%
```

Đơn vị phải thống nhất trước khi cộng. Không cộng giá trị 30 kg với giá trị 25 mang đơn vị khác rồi coi đó là 55 kg.

Trong hệ thống có nhiều điểm dừng, dùng cân bằng tải theo thứ tự sự kiện:

```text
Tải sau một điểm dừng
= tải trước điểm dừng + tải vừa lấy lên - tải vừa dỡ xuống
```

Kiểm tra giá trị lớn nhất trên các chặng. Không lấy trung bình tải của cả hành trình để hợp thức hóa một chặng vượt giới hạn.

### 4.2. Vì sao “cùng tuyến” chưa đủ?

Cùng tuyến chỉ là điều kiện thuận lợi ban đầu. Trước khi chốt một phương án thực tế, còn phải xem:

- Điểm lấy và điểm giao cụ thể, thứ tự điểm dừng.
- Cửa sổ nhận hàng và giờ hoạt động của kho.
- Khả năng cùng tồn tại trên xe về loại hàng, điều kiện bảo quản và quy cách xếp.
- Tải trọng, thể tích và những giới hạn công suất khác được dùng trong hệ thống.
- Lịch khả dụng của nguồn lực và xác nhận dịch vụ của nhà vận tải.

Bài chỉ cung cấp tải trọng nên kết quả tính tải không chứng minh đã đáp ứng tất cả các điều kiện trên. Nếu thiếu thể tích, ghi “chưa đủ dữ liệu kiểm tra thể tích”, không ghi “thể tích đạt”.

Đặc biệt, việc A và B cùng được lọc ra trong một danh sách của Transportation Cockpit không có nghĩa hệ thống đã chứng minh chúng đủ điều kiện ghép chung.

### 4.3. Không sửa dữ liệu để làm mất cảnh báo

Nếu kết quả kiểm tra cho thấy vượt tải, không xử lý bằng cách:

- Đổi công suất từ 50 thành 55 mà không có nguồn lực hợp lệ.
- Giảm tải B từ 25 xuống 20 chỉ trên TM nhưng không có thay đổi nghiệp vụ nguồn.
- Đổi đơn vị khối lượng để con số nhỏ hơn.
- Xóa một FU làm cho tổng hiển thị vừa tải.
- Bỏ qua cảnh báo rồi ghi kết quả kiểm thử là đạt.

Cần kiểm tra công suất mà FO thực sự đang dùng, không chỉ một giá trị trên bảng mô tả bên ngoài. Tài liệu SAP TM nêu rằng với FO, công suất có thể được lấy từ vehicle resource được nhập vào chứng từ. Kiểm tra cả đối tượng nguồn và giá trị hiển thị tại FO của hệ thống thử. [SAP Help: Quantities and Capacities](https://help.sap.com/docs/SAP_TRANSPORTATION_MANAGEMENT/54cf405c9d9e4c96bf091967ea29d6a7/bce095b80b15433a9454e527185ea26e.html)

## 5. Chuẩn bị môi trường và hồ sơ kiểm thử

### 5.1. Ghi phiên bản trước khi thao tác

Lập một phiếu thử với các trường:

| Trường | Nội dung phải ghi |
|---|---|
| Sản phẩm và phiên bản | SAP TM độc lập hay TM trong S/4HANA; phiên bản triển khai |
| Bối cảnh tích hợp | Nhu cầu đến từ đơn nguồn nào; mức order-based hay delivery-based nếu có |
| Cách lập kế hoạch | Thủ công trong cockpit hoặc công cụ được môi trường thử hỗ trợ |
| Hồ sơ lập kế hoạch | Mã profile đang dùng và phạm vi kiểm tra công suất |
| Công suất thử | 50 kg, nguồn giá trị và đơn vị |
| Mã nguồn | Hai đơn, các dòng, FU/chặng tương ứng |
| Quyền người dùng | Quyền lập kế hoạch, thay đổi phân công và xem phản hồi |
| Điểm khôi phục | Trạng thái đầu độc lập trước mỗi nhánh |

Planning profile ảnh hưởng đến hành vi lập kế hoạch, nên kết quả phải gắn với profile cụ thể. Không suy rằng cấu hình của một hệ thống khác sẽ cho cùng loại thông báo. [SAP Help: Planning Profile](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/6605b496678b472295c3e836b4a679c5.html)

### 5.2. Kiểm tra đầu vào

Trước khi ghép:

1. Mở nguồn A và B, ghi lượng/tải cần phục vụ.
2. Tìm các FU/chặng thực tế bằng tham chiếu nguồn, không chỉ bằng tên khách.
3. Xác nhận tải đang xét đúng 30 kg và 25 kg.
4. Xem có phân công cũ hoặc chứng từ đang thực hiện hay không.
5. Ghi tổng nhu cầu đầu vào và lượng chưa được phục vụ.
6. Kiểm tra nguồn công suất 50 kg.
7. Đảm bảo nhánh thử chưa có xuất hàng hoặc xác nhận vận chuyển thực tế.

Nếu B đã nằm trên một FO khác, việc thêm B vào FO thử phải được kiểm soát như một thay đổi phân công. Không giữ một bản cũ và tạo thêm bản mới rồi chỉ xem bản mới khi tính tải.

Nếu dữ liệu đã có thực hiện, không dùng quy trình sửa kế hoạch trước vận chuyển để đảo ngược lịch sử. Hãy khôi phục bản thử riêng hoặc chuyển cho người phụ trách thiết kế một phép thử phù hợp.

## 6. Luồng thực hành: thử ghép, phát hiện quá tải và tách chuyến

### Bước 1: chọn nhu cầu để xem xét

Trong giao diện lập kế hoạch phù hợp, lọc hai nhu cầu liên quan đến A và B. Đối chiếu trực tiếp các mã nguồn, chặng và khối lượng.

Lưu bảng đầu vào:

| Nguồn | Tải cần phục vụ | FU/chặng thực tế | Phân công trước thử |
|---|---:|---|---|
| A | 30 kg | Người học ghi mã | Chưa phân công trong nhánh thử |
| B | 25 kg | Người học ghi mã | Chưa phân công trong nhánh thử |

Nếu cockpit không hiện một nhu cầu, kiểm tra tiêu chí chọn và thời hạn lập kế hoạch trước. Không tạo một bản nhu cầu thay thế chỉ vì bản gốc chưa hiện trong danh sách.

### Bước 2: lập đề xuất gom trên cùng một chuyến

Thực hiện hoặc mô phỏng việc chọn cả hai nhu cầu cho một phương tiện có giới hạn 50 kg trong môi trường thử.

Ghi rõ đây là **đề xuất đang kiểm tra**, chưa phải lệnh cho xe xuất bến. Chụp hoặc xuất bằng chứng gồm tải tổng, giới hạn và các nhu cầu đang được xét.

Nếu công cụ từ chối ngay khi gán B, giữ kết quả đó. Không cần ép tạo ra một FO quá tải chỉ để chụp màn hình.

Nếu công cụ cho lưu nhưng phát cảnh báo hoặc chưa chạy kiểm tra, phải ghi đúng quan sát. “Lưu được” không phải tiêu chí chấp nhận nghiệp vụ cho phương án vượt tải.

### Bước 3: phân loại kết quả kiểm tra

Phân biệt ba lớp kết quả:

| Lớp | Câu hỏi |
|---|---|
| Số học tải | Tải trên chặng chung có vượt 50 kg không? |
| Hành vi hệ thống | Hệ thống chặn, cảnh báo hay chưa kiểm tra? |
| Quyết định vận hành | Người lập kế hoạch có cho phương án đi vào thực hiện không? |

Bài yêu cầu phương án vượt tải **không được chấp nhận để thực hiện**, bất kể giao diện biểu diễn lỗi bằng cách nào.

Nếu mong muốn thiết kế là chặn cứng nhưng hiện tại chỉ cảnh báo, ghi một sai lệch cấu hình/kiểm soát để xử lý. Không tự thay cấu hình toàn hệ thống trong lúc thử một bài nghiệp vụ.

### Bước 4: chọn cách tách không làm thay đổi đơn

Phương án cơ sở là giữ nguyên hai nhu cầu:

- Chuyến A nhận toàn bộ tải 30 kg.
- Chuyến B nhận toàn bộ tải 25 kg.

Nếu hai nhu cầu đang nằm trên một FO dự kiến, tách phân công theo chức năng được môi trường cho phép. Mục tiêu là chuyển nhu cầu B sang chuyến dự kiến riêng hoặc về danh sách chờ trước khi phân công lại.

Không có yêu cầu chia A hoặc B thành các phần nhỏ trong bài này. Đặc biệt, không tự chọn 30 kg cộng 20 kg rồi để lại 5 kg, vì đó là một chính sách giao từng phần khác và cần dữ liệu, phê duyệt riêng.

Nếu cấu hình trước đó đã gộp nhu cầu thành một FU, trước khi chia FU phải kiểm tra tham chiếu và khả năng chia của từng dòng. Không cắt một kiện hoặc dòng không được phép chia chỉ để đạt một phép cộng đẹp.

### Bước 5: lập hai chứng từ kế hoạch hoặc giữ nhu cầu chờ

Ghi mã FO thực tế của từng phương án; không dùng nhãn A/B như thể đó là số SAP cấp.

| Phương án | Nhu cầu | Tải | Điều còn phải xác minh |
|---|---|---:|---|
| Chuyến cho A | Nguồn A và đúng chặng | 30 kg | Nguồn lực, lịch, nhà vận tải và các ràng buộc khác |
| Chuyến cho B | Nguồn B và đúng chặng | 25 kg | Nguồn lực, lịch, nhà vận tải và các ràng buộc khác |

Hai dòng này là hai **chuyến cần phục vụ**, không chứng minh có hai xe đang rảnh. Nếu dự định dùng lại một xe, phải có lịch không chồng lấn, thời gian quay đầu và cửa sổ giao phù hợp. Dữ liệu bài không đủ để tự xác nhận điều đó.

Một bản nháp FO cho B có thể tồn tại để theo dõi phương án, nhưng phải phân biệt rõ bản nháp đó với công suất đã được bảo đảm.

### Bước 6: kiểm tra tải và liên kết sau tách

Đọc lại:

1. Danh sách nhu cầu trên FO cho A.
2. Danh sách nhu cầu trên FO cho B hoặc trong danh sách chờ.
3. Tải trên từng chặng của từng chuyến.
4. Tham chiếu từ nhu cầu về đơn/dòng nguồn.
5. Phân công cũ đã được bỏ hoặc thay thế đúng cách hay chưa.
6. Trạng thái thực hiện và chứng từ xuất có giữ nguyên như trước thử hay không.

Đối chiếu theo cả hai chiều: từ nguồn đi tới kế hoạch và từ kế hoạch truy ngược nguồn. Chỉ xem tổng tải của hai FO có thể bỏ sót việc một nguồn bị gán nhầm sang nguồn khác.

## 7. Nhánh ngoại lệ: nhà vận tải từ chối chuyến thứ hai

### 7.1. Đã lập kế hoạch không có nghĩa đã nhận chuyến

Nhánh này giả định phần phục vụ A được giữ theo phương án đã có, còn nhà vận tải từ chối chuyến cho B. Phản hồi từ chối không làm nhu cầu 25 kg biến mất.

Đối với B:

- Lưu đúng phản hồi và tham chiếu đến chuyến/đề nghị vận chuyển.
- Không đánh dấu đã có công suất được xác nhận.
- Giữ 25 kg chưa được phục vụ trong danh sách chờ hoặc cơ chế ngoại lệ tương ứng.
- Chưa tạo xác nhận giao hàng chỉ để đóng công việc lập kế hoạch.
- Xem xét nguồn lực hoặc phương án thay thế theo thẩm quyền.
- Cập nhật dự kiến và lý do; giữ lịch sử của mốc dự kiến cũ.

Các cụm “chờ phân công”, “được nhận” và “từ chối” ở đây là mô tả nghiệp vụ. Khi ghi hồ sơ, sao chép trạng thái thật từ giao diện SAP hoặc thông điệp tích hợp; không tự coi chúng là tên enum chuẩn của mọi phiên bản.

### 7.2. Hai cách biểu diễn nhu cầu chờ

Tùy thiết kế, B có thể:

1. Được bỏ phân công khỏi FO chưa khả thi và trở lại nhóm nhu cầu chưa lập kế hoạch.
2. Vẫn có FO dự kiến hoặc hồ sơ ngoại lệ, nhưng chưa có công suất được nhận.

Chỉ chọn cách môi trường thử hỗ trợ và dự án phê duyệt. Dù dùng cách nào, báo cáo phải nhận diện được **25 kg chờ phục vụ**.

Không đếm B vào cả “đã bảo đảm vận chuyển” lẫn “chờ phục vụ”. Nếu danh sách kỹ thuật vẫn hiện B dưới một FO dự kiến, bổ sung tiêu chí nghiệp vụ về phản hồi/công suất để phân biệt, thay vì chỉ dùng sự tồn tại của FO.

### 7.3. Cập nhật giờ dự kiến mà không bịa lịch

Tình huống không có giờ giao cụ thể hay thời gian chạy nên không thể tính một ETA chính xác.

Phiếu ngoại lệ nên có:

| Trường | Cách điền |
|---|---|
| Nguồn bị ảnh hưởng | Đơn B, các dòng và nhu cầu thực tế |
| Lượng chưa được phục vụ | 25 kg |
| Nguyên nhân | Chuyến thứ hai bị nhà vận tải từ chối |
| Dự kiến cũ | Chép mốc đã có nếu tồn tại |
| Dự kiến mới | Chỉ ghi khi có căn cứ về công suất và hành trình |
| Khi chưa có căn cứ | Ghi chưa xác định/chờ xác nhận theo quy trình thử |
| Người xử lý | Vai trò được giao tìm phương án thay thế |
| Lần cập nhật | Thời điểm cập nhật và nguồn thông tin |

Nếu có thông tin mới hợp lệ, lưu cả giờ dự kiến mới và bằng chứng tạo ra nó. Không đổi giờ hẹn đã được khách duyệt thành giờ dự kiến nội bộ để che một chậm trễ.

Trong bài học chỉ mô tả nội dung cần thông báo cho bộ phận liên quan. Không gửi tin cho khách hay nhà vận tải thật trong môi trường học tập.

### 7.4. Chống lặp khi xử lý phản hồi

Thử nhận lại cùng một phản hồi từ chối. Kết quả phải giữ nguyên nhu cầu B và một lịch sử xử lý có thể truy vết, không tạo thêm 25 kg hoặc thêm một nhu cầu giả.

Khi một phương án thay thế được chấp nhận trong một phép thử mở rộng:

- Truy đúng nhu cầu B đang chờ.
- Chỉ tạo hoặc thay đổi phân công cần thiết.
- Đóng hoặc thay thế phương án cũ theo quy trình.
- Đối chiếu không có hai phương án cùng được xem là đang bảo đảm cho cùng một nhu cầu.
- Không xóa lịch sử từ chối ban đầu.

Đây là yêu cầu kiểm soát đầu ra của bài thử, không phải khẳng định một cơ chế chống lặp kỹ thuật cụ thể đã được cài đặt.

## 8. Sổ đối chiếu: phân biệt nhu cầu, công suất và thực hiện

Nên duy trì ba góc nhìn, không gộp chúng vào một cột “đã xong”:

| Góc nhìn | Ví dụ câu hỏi |
|---|---|
| Nhu cầu | Toàn bộ 55 kg thuộc về hai nguồn nào? |
| Bảo đảm vận chuyển | Bao nhiêu kg đã có phương án và công suất/nhận chuyến đáp ứng điều kiện thử? |
| Thực hiện vật lý | Bao nhiêu kg thực sự đã xuất hoặc được giao? |

Trong nhánh trước xuất hàng, tổng đã thực hiện vẫn bằng 0. Phân công nhu cầu vào FO không phải bằng chứng của một lần xuất kho.

Sổ trạng thái có thể thiết kế như sau; các nhãn dưới đây là nhãn của phiếu thử, không phải trạng thái SAP bắt buộc:

| Nguồn | Nhu cầu | FO/phương án | Công suất được bảo đảm? | Chờ phục vụ | Đã thực hiện |
|---|---:|---|---|---:|---:|
| A | Người học điền | Mã thực tế | Theo bằng chứng | Người học điền | 0 |
| B | Người học điền | Mã thực tế hoặc chưa có | Theo bằng chứng | Người học điền | 0 |

Điều kiện cân bằng cho thời điểm chưa xuất:

```text
Tổng nhu cầu
= nhu cầu đã có vận chuyển được bảo đảm
+ nhu cầu chưa có vận chuyển được bảo đảm
```

Không cộng thêm một lần tải của FU vào tải của FO, vì đó thường là hai góc nhìn của cùng một lượng hàng. Khi báo cáo ở mức dòng hoặc chặng, thống nhất khóa đếm trước khi tổng hợp.

Nếu một FU đi nhiều chặng, đếm theo chặng là cần thiết để xem công suất nhưng không được dùng tổng các chặng làm lượng bán tăng thêm. Bảng nhu cầu nguồn và bảng tải theo chặng có mục đích khác nhau.

## 9. Các lỗi thường gặp và cách tìm bằng chứng

| Hiện tượng | Nguy cơ | Kiểm tra trước tiên |
|---|---|---|
| Tổng tải trên FO nhìn như 50 kg thay vì đủ hai lô | Có lượng bị bỏ sót hoặc đơn vị sai | Danh sách dòng nguồn, tải từng FU/chặng, phép đổi đơn vị |
| Hai FO cùng hiển thị nhu cầu B | Có thể còn phân công cũ hoặc báo cáo lặp | Quan hệ phân công thực tế và phiên bản kế hoạch |
| Chuyến B bị từ chối nhưng báo cáo vẫn “đã đủ xe” | Đếm bản dự kiến như công suất chắc chắn | Phản hồi nhận chuyến và tiêu chí báo cáo |
| Mất 25 kg sau khi xóa FO nháp | Nhu cầu bị lọc mất hoặc xử lý sai | Truy từ đơn B đến nhu cầu còn mở |
| Đổi công suất 50 thành 55 để hết lỗi | Mất tính đúng của phép thử | Nguồn công suất, lịch sử thay đổi, nguồn lực thực |
| Tách A/B làm lượng xuất kho thay đổi | Nhầm lập kế hoạch với thực hiện | Chứng từ xuất, xác nhận, tích hợp kho |
| Chưa có lịch mới nhưng hệ thống báo đúng hẹn | Dùng dự kiến giả hoặc mốc sai | Giờ hẹn đã duyệt, căn cứ ETA, trạng thái chờ |
| Chỉ có cảnh báo dù yêu cầu thử là chặn | Thiếu kiểm soát ở mức thiết kế | Profile, quy tắc kiểm tra, bước chặn thực hiện |

Không sửa trực tiếp giá trị trên một báo cáo để “khớp” tổng. Đi từ đơn nguồn, quan hệ nhu cầu và phân công đến chứng từ thực hiện.

## 10. Bộ phép thử đề nghị

Mỗi phép thử bắt đầu từ bản dữ liệu riêng hoặc điểm khôi phục đã ghi. Chưa cần chạy tối ưu hóa phức tạp để kiểm tra phép cộng tải và bảo toàn nhu cầu.

| Mã thử cục bộ | Thao tác | Điều kiện chấp nhận |
|---|---|---|
| T01 | Đối chiếu A và B trước lập kế hoạch | Đúng hai nguồn; 30 kg và 25 kg; chưa thực hiện |
| T02 | Xét hai lô cùng trên một xe 50 kg | Nhận diện vượt tải; không chấp nhận để thực hiện |
| T03 | Tách nguyên hai nhu cầu | Mỗi nhu cầu được theo dõi đúng; không chia nhỏ trái phép |
| T04 | Đọc lại FO/phương án sau tách | Mỗi chuyến không quá 50 kg theo tải được giao |
| T05 | Nhà vận tải từ chối chuyến cho B | 25 kg còn chờ; lý do và dự kiến được cập nhật đúng căn cứ |
| T06 | Nhận lại cùng phản hồi từ chối | Không nhân đôi nhu cầu hoặc kết quả xử lý |
| T07 | Truy ngược từ cả hai phương án | Không mất nguồn và không phân công phục vụ trùng |
| T08 | Kiểm tra trước xuất | Không phát sinh xuất kho hoặc giao thực tế chỉ do tách kế hoạch |

Nếu cần thử ranh giới 50 kg, dùng một bản sao riêng và dữ liệu được người hướng dẫn phê duyệt. Không âm thầm thay B từ 25 thành 20 trong T02 rồi báo rằng tình huống gốc đã đạt.

Kết quả mỗi phép thử phải có ba ô: **mong đợi**, **quan sát thực tế**, **đạt/chưa đạt/chưa chạy**. Bài hướng dẫn cung cấp mong đợi, không tự điền ô quan sát thay cho người thực hành.

## 11. Bài tập: tự lập kế hoạch và hồ sơ ngoại lệ

Dùng đúng dữ kiện ở mục 2, chưa xem phần tự đối chiếu bên dưới.

### Yêu cầu A: chứng minh quyết định tách

1. Tính tải nếu A và B cùng đi trên một xe.
2. Tính tải vượt giới hạn, tải còn trống và tỷ lệ sử dụng.
3. Giải thích vì sao cùng tuyến chưa đủ để nhận phương án.
4. Đề xuất cách phân công giữ nguyên từng đơn.
5. Liệt kê ít nhất ba dữ liệu còn thiếu trước khi xác nhận hai chuyến có thể thực hiện.

### Yêu cầu B: bảo toàn nhu cầu

Lập bảng gồm nguồn, tải, FU/chặng, FO hoặc phương án chờ, công suất được bảo đảm và đã thực hiện.

Giải thích cách kiểm tra nếu báo cáo vẫn hiện B dưới một FO dự kiến nhưng nhà vận tải chưa nhận. Nêu khóa hoặc quan hệ cần dùng để không đếm cùng nhu cầu hai lần.

### Yêu cầu C: xử lý từ chối chuyến thứ hai

Giả định chuyến cho A được giữ theo phương án có bằng chứng; nhà vận tải từ chối chuyến cho B.

- Ghi lượng được phục vụ theo phương án đã bảo đảm và lượng còn chờ.
- Viết nội dung một phiếu ngoại lệ nội bộ.
- Nêu cách cập nhật giờ dự kiến khi chưa có công suất thay thế.
- Mô tả kết quả cần giữ khi nhận lại cùng phản hồi từ chối.
- Cho biết những bằng chứng còn thiếu để đóng ngoại lệ của B.

Không yêu cầu gửi phiếu hoặc liên hệ bất kỳ bên nào thật.

### Yêu cầu D: phân biệt với ca chính

Giải thích vì sao không được sửa FO-81 thành 30 kg và không được cộng nhánh 55 kg vào 75 chiếc giao của SO-08.

## 12. Tự đối chiếu

### 12.1. Kết quả tính tải

```text
Tải ghép = 30 + 25 = 55 kg
Giới hạn = 50 kg
Vượt giới hạn = 55 - 50 = 5 kg
Tải còn trống theo phép trừ = 50 - 55 = -5 kg
Tỷ lệ sử dụng = 55 / 50 × 100% = 110%
```

Giá trị âm của tải còn trống thể hiện quá tải, không phải một công suất có thể sử dụng.

Hai chuyến theo phương án giữ nguyên đơn:

| Chuyến | Tải | Công suất thử | Sử dụng theo tải | Dư tải trọng |
|---|---:|---:|---:|---:|
| Cho A | 30 kg | 50 kg | 60% | 20 kg |
| Cho B | 25 kg | 50 kg | 50% | 25 kg |

Đây là kiểm tra từng chuyến theo một loại công suất 50 kg. Không lấy tổng hai công suất thành 100 kg để kết luận chắc chắn có 100 kg công suất thực tế sẵn sàng. Muốn dùng hai xe hoặc một xe chạy hai lượt phải có bằng chứng nguồn lực và lịch phù hợp.

Tách chuyến giải quyết vi phạm tải của đề xuất ghép nhưng chưa tự giải quyết lịch, thể tích hoặc nhận chuyến.

### 12.2. Kết quả khi chuyến B bị từ chối

Trong nhánh giả định A đã có vận chuyển được bảo đảm:

```text
Nhu cầu gốc = 55 kg
Đã có vận chuyển được bảo đảm = 30 kg của A
Chưa có vận chuyển được bảo đảm = 25 kg của B
Đối chiếu = 30 + 25 = 55 kg
Đã thực hiện trước xuất = 0 kg
```

Không ghi 55 kg đã giao. Nếu B vẫn có FO dự kiến, 25 kg vẫn thuộc phần chưa được bảo đảm cho đến khi các điều kiện nhận chuyến/công suất của phép thử được đáp ứng.

Phiếu ngoại lệ đúng cần nêu B, 25 kg, chuyến thứ hai bị từ chối, thời điểm nhận phản hồi, người xử lý và tình trạng dự kiến. Khi chưa có căn cứ lịch mới, ghi chờ xác nhận thay vì bịa một giờ.

Nhận lại cùng phản hồi không làm tổng nhu cầu tăng thành 80 kg và không tự sinh thêm một chuyến thay thế. Việc đóng ngoại lệ cần chứng minh phương án mới, nhận chuyến/công suất, lịch và quan hệ phân công không còn mâu thuẫn.

### 12.3. Không thay đổi các số của ca chính

FO-81 và FO-82 thuộc luồng giao 50 chiếc rồi 25 chiếc của ca chính. Nhánh đang học là phép thử độc lập với tải 30 kg và 25 kg. Vì vậy không đổi lượng giao 75 chiếc, doanh thu, hàng trả hoặc công nợ ca chính chỉ do thử tách chuyến.

Không dùng giá cước của hai chuyến ca chính để khẳng định chi phí của hai chuyến thử. Phạm vi bài chưa cung cấp đầy đủ điều kiện tính cước cho nhánh độc lập.

## 13. Hồ sơ nghiệm thu tối thiểu

Một kết quả có thể bàn giao cần chứa:

- Bản dữ liệu đầu vào chứng minh A = 30 kg, B = 25 kg, xe = 50 kg.
- Phép tính quá tải và bằng chứng hệ thống quan sát được khi thử ghép.
- Mã nguồn, FU/chặng và FO/phương án sau tách.
- Tải từng chuyến và kiểm tra liên kết hai chiều.
- Phản hồi từ chối chuyến B, phần 25 kg chờ phục vụ và tình trạng dự kiến.
- Kết quả nhận lại cùng phản hồi, không trùng nhu cầu.
- Kiểm tra chưa có thay đổi xuất kho/giao thực tế do thao tác kế hoạch.
- Phiên bản SAP, profile, thời điểm thử và phân biệt rõ bước đã chạy với bước chỉ thiết kế.

**Kết luận:** Gom nhu cầu không đồng nghĩa với ghép được trên một xe. Với hai lô đồng thời 30 kg và 25 kg, xe 50 kg không đáp ứng. Tách thành phương án 30 kg và 25 kg, giữ nguyên tham chiếu từng đơn, kiểm tra công suất từng chuyến và giữ 25 kg chờ xử lý khi chuyến thứ hai bị từ chối. Chỉ xác nhận đã sẵn sàng thực hiện khi có đủ bằng chứng, không chỉ vì đã tồn tại hai freight order.
